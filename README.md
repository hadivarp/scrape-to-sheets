# Scrape to Sheets

A config-driven scraper. A JSON file describes the page; it writes CSV, or appends to a Google
Sheet. The CSV path uses the Python standard library alone — nothing to install.

**Live, with the rows from a real run: https://hadivarp.github.io/scrape-to-sheets/**

![A terminal running the scraper across three catalogue pages and writing sixty rows to CSV](docs/demo.gif)

## Run it

```bash
python3 src/scrape.py configs/books.json --check-robots
```

```
[1/3] https://books.toscrape.com/catalogue/page-1.html
      20 rows  (total 20)
[2/3] https://books.toscrape.com/catalogue/page-2.html
      20 rows  (total 40)
[3/3] https://books.toscrape.com/catalogue/page-3.html
      20 rows  (total 60)

wrote 60 rows to out/books.csv  (9.2s)
```

The recording above is that command, not a re-enactment: the timings in the GIF are the timings
of the run.

## The config

```json
{
  "start_urls": ["https://books.toscrape.com/catalogue/page-1.html"],
  "next_page":  "li.next a[href]",
  "max_pages":  3,
  "delay_seconds": 1.0,
  "row_selector": "article.product_pod",
  "fields": {
    "title":  { "selector": "h3 a", "attr": "title" },
    "price":  { "selector": "p.price_color", "clean": "money" },
    "rating": { "selector": "p.star-rating", "attr": "class", "clean": "rating" },
    "url":    { "selector": "h3 a", "attr": "href", "clean": "absolute" }
  }
}
```

`clean` runs one of `money` (`£51.77` → `51.77`), `rating` (`star-rating Three` → `3`),
`number`, `absolute` (relative href → absolute URL), or nothing.

Selectors: `tag`, `.class`, `#id`, `[attr]`, `[attr="v"]`, `[attr^="v"]`, descendant and `>`.
Pseudo-classes and sibling combinators are deliberately not supported — a page that needs them
usually needs a real browser, not a parser.

## Google Sheets

```bash
pip install -r requirements-sheets.txt
python3 src/scrape.py configs/books.json --sheet "My Sheet" --creds service-account.json
```

This is the one part that cannot be stdlib-only: Google needs an RS256-signed JWT and Python has
no RSA built in. Make a service account, enable the Sheets API, download its JSON key, and share
the sheet with the `client_email` inside that key as an Editor.

**Keep the key file out of the repository.** `.gitignore` already refuses the usual names.

## Scrape only what you may

The bundled config targets [books.toscrape.com](https://books.toscrape.com), which exists for
this purpose. Before pointing it anywhere else, read that site's terms; `--check-robots` will
refuse any URL the site's `robots.txt` disallows, and the config's `delay_seconds` keeps one
second between requests by default. It sends a real User-Agent that names this project rather
than impersonating a browser.

## Layout

```
src/scrape.py     fetch, paginate, extract, clean, write
src/selectors.py  a small CSS engine over html.parser
src/sheets.py     the optional Google Sheets writer
configs/          one JSON file per site
out/              the CSV it writes
docs/make-demo-gif.py   records a real run and renders the GIF above
```

MIT licensed.
