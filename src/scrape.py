#!/usr/bin/env python3
"""Config-driven scraper: a JSON file describes the page, this writes CSV (and optionally a
Google Sheet). Standard library only, so there is nothing to install.

    python3 src/scrape.py configs/books.json
    python3 src/scrape.py configs/books.json --out out/books.csv
    python3 src/scrape.py configs/books.json --sheet "My Sheet" --creds service-account.json

Scrape what you are allowed to scrape. The bundled config targets books.toscrape.com, which
exists for this purpose. Before pointing it anywhere else, read that site's terms and its
robots.txt; --check-robots does the second part for you.
"""
from __future__ import annotations
import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from selectors import parse, select, select_one  # noqa: E402

UA = "scrape-to-sheets/1.0 (+https://github.com/hadivarp/scrape-to-sheets)"
RATINGS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


def fetch(url: str, timeout: float = 20.0, retries: int = 3) -> str:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                charset = r.headers.get_content_charset() or "utf-8"
                return r.read().decode(charset, errors="replace")
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            if attempt < retries - 1:
                wait = 2 ** attempt
                print(f"  retry in {wait}s ({e})", file=sys.stderr)
                time.sleep(wait)
    raise SystemExit(f"could not fetch {url}: {last}")


def robots_allows(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(f"{parts.scheme}://{parts.netloc}/robots.txt")
    try:
        rp.read()
    except Exception:
        return True          # no robots.txt served is not a refusal
    return rp.can_fetch(UA, url)


def clean(value: str | None, how: str | None, base_url: str) -> str:
    if value is None:
        return ""
    v = value.strip()
    if how == "money":
        m = re.search(r"[-+]?\d[\d,]*\.?\d*", v)
        return m.group(0).replace(",", "") if m else ""
    if how == "rating":
        for word, n in RATINGS.items():
            if word in v:
                return str(n)
        return ""
    if how == "absolute":
        return urllib.parse.urljoin(base_url, v)
    if how == "number":
        m = re.search(r"-?\d+", v.replace(",", ""))
        return m.group(0) if m else ""
    return re.sub(r"\s+", " ", v)


def extract(doc, cfg, base_url):
    rows = []
    for node in select(doc, cfg["row_selector"]):
        row = {}
        for name, spec in cfg["fields"].items():
            target = select_one(node, spec["selector"]) if spec.get("selector") else node
            if target is None:
                row[name] = ""
                continue
            raw = target.attr(spec["attr"]) if spec.get("attr") else target.text()
            if isinstance(raw, list):
                raw = " ".join(raw)
            row[name] = clean(raw, spec.get("clean"), base_url)
        rows.append(row)
    return rows


def write_csv(rows, path: Path, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description="Config-driven scraper to CSV or Google Sheets.")
    ap.add_argument("config", type=Path)
    ap.add_argument("--out", type=Path, help="CSV path (default out/<name>.csv)")
    ap.add_argument("--sheet", help="Google Sheet name or id to append to")
    ap.add_argument("--creds", type=Path, help="service account JSON for --sheet")
    ap.add_argument("--max-pages", type=int, help="override the config")
    ap.add_argument("--check-robots", action="store_true", help="refuse any URL robots.txt disallows")
    args = ap.parse_args()

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    fields = list(cfg["fields"])
    out = args.out or Path("out") / f"{cfg['name']}.csv"
    max_pages = args.max_pages or cfg.get("max_pages", 1)
    delay = float(cfg.get("delay_seconds", 1.0))

    url = cfg["start_urls"][0]
    rows, page = [], 0
    t0 = time.time()

    while url and page < max_pages:
        page += 1
        if args.check_robots and not robots_allows(url):
            print(f"robots.txt disallows {url} — stopping", file=sys.stderr)
            break

        print(f"[{page}/{max_pages}] {url}")
        doc = parse(fetch(url))
        got = extract(doc, cfg, url)
        rows.extend(got)
        print(f"      {len(got)} rows  (total {len(rows)})")

        nxt = select_one(doc, cfg["next_page"]) if cfg.get("next_page") else None
        url = urllib.parse.urljoin(url, nxt.attr("href")) if nxt else None
        if url and page < max_pages:
            time.sleep(delay)

    write_csv(rows, out, fields)
    print(f"\nwrote {len(rows)} rows to {out}  ({time.time() - t0:.1f}s)")

    if args.sheet:
        from sheets import append_rows          # imported only when asked for
        if not args.creds:
            raise SystemExit("--sheet needs --creds pointing at a service account JSON file")
        n = append_rows(args.sheet, args.creds, fields, rows)
        print(f"appended {n} rows to the sheet {args.sheet!r}")


if __name__ == "__main__":
    main()
