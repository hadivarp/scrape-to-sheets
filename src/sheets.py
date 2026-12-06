"""Append rows to a Google Sheet.

This is the one part that cannot be stdlib-only: talking to Google needs an RS256-signed JWT,
and Python's standard library has no RSA. Two packages carry it, and they are imported only
when --sheet is used, so the CSV path stays dependency-free:

    pip install -r requirements-sheets.txt

Credentials: make a service account in Google Cloud, enable the Sheets API, download its JSON
key, and share the target sheet with the service account's e-mail (it appears inside that JSON
as "client_email") giving it Editor access.

The key file is a secret. Keep it outside the repository; .gitignore already refuses the usual
names. Nothing in this project ever needs a wallet key, a seed phrase or an exchange login.
"""
from __future__ import annotations
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def _client(creds_path: Path):
    try:
        import gspread
        from google.oauth2.service_account import Credentials
    except ImportError as e:
        raise SystemExit(
            "Google Sheets output needs two packages:\n"
            "    pip install -r requirements-sheets.txt\n"
            f"(missing: {e.name})"
        ) from e

    if not creds_path.exists():
        raise SystemExit(f"credentials file not found: {creds_path}")
    creds = Credentials.from_service_account_file(str(creds_path), scopes=SCOPES)
    return gspread.authorize(creds)


def append_rows(sheet: str, creds_path: Path, fields: list[str], rows: list[dict]) -> int:
    """Append rows to the first worksheet of `sheet`, writing a header row if it is empty.

    `sheet` is a spreadsheet name or a spreadsheet id. Returns the number of rows appended.
    """
    gc = _client(Path(creds_path))
    try:
        book = gc.open_by_key(sheet) if len(sheet) > 30 and "/" not in sheet else gc.open(sheet)
    except Exception as e:
        raise SystemExit(
            f"could not open the sheet {sheet!r}: {e}\n"
            "Check the name or id, and that the sheet is shared with the service account's "
            "client_email as an Editor."
        ) from e

    ws = book.sheet1
    if not ws.get_all_values():
        ws.append_row(fields, value_input_option="RAW")

    payload = [[r.get(f, "") for f in fields] for r in rows]
    if payload:
        ws.append_rows(payload, value_input_option="RAW")
    return len(payload)
