"""Opening-balance CSV import (§15.4 G6)."""

import csv
import io
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from apps.accounts.models import Organization
from apps.core.audit import record
from apps.gst.domain.periods import fy_bounds
from apps.ledger.domain.chart import Nature
from apps.ledger.domain.posting import OpeningRow, PostingError, Ref, opening_postings
from apps.ledger.models import Account, JournalEntry, SourceType
from apps.ledger.services.chart import ensure_chart
from apps.ledger.services.posting import sync_source

ACCOUNT_COLUMNS = ("account", "code", "name")
CSV_TEMPLATE = "account,debit,credit\n1400,250000.00,0\n3100,0,250000.00\n"


class OpeningBalanceError(ValueError):
    pass


def _money(value: str, where: str) -> Decimal:
    text = (value or "").strip().replace(",", "") or "0"
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise OpeningBalanceError(f"{where}: {value!r} is not an amount") from exc
    if amount != amount.quantize(Decimal("0.01")):
        raise OpeningBalanceError(f"{where}: {value!r} has more than 2 decimal places")
    return amount


def _rows(data: bytes) -> list[dict[str, str]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise OpeningBalanceError("File is not UTF-8 text.") from exc
    reader = csv.DictReader(io.StringIO(text))
    headers = {(h or "").strip().lower() for h in reader.fieldnames or []}
    if not headers & set(ACCOUNT_COLUMNS) or not {"debit", "credit"} <= headers:
        raise OpeningBalanceError("CSV needs columns: account (code or name), debit, credit.")
    return [{(k or "").strip().lower(): (v or "") for k, v in r.items()} for r in reader]


def _account_key(row: dict[str, str]) -> str:
    return next((row[c].strip() for c in ACCOUNT_COLUMNS if row.get(c, "").strip()), "")


def parse(org: Organization, data: bytes) -> list[OpeningRow]:
    rows = _rows(data)
    # ponytail: loads every ledger of the org to match names; fine to a few thousand ledgers.
    every = list(Account.objects.for_org(org))
    accounts = {a.name.lower(): a for a in every} | {a.code.lower(): a for a in every}
    out: list[OpeningRow] = []
    unknown: list[str] = []
    for n, row in enumerate(rows, start=1):
        key = _account_key(row)
        if not key:
            continue
        account = accounts.get(key.lower())
        if account is None:
            unknown.append(f"row {n}: unknown account {key!r}")
            continue
        out.append(
            OpeningRow(
                n,
                Ref("account", str(account.pk)),
                Nature(account.nature),
                _money(row.get("debit", ""), f"row {n} debit"),
                _money(row.get("credit", ""), f"row {n} credit"),
                account.name,
            )
        )
    if unknown:
        raise OpeningBalanceError("; ".join(unknown))
    if not out:
        raise OpeningBalanceError("No opening-balance rows found.")
    return out


def import_opening_balances(
    org: Organization, fy: str, data: bytes, *, actor: Any
) -> JournalEntry | None:
    """Dated the day before the FY starts; re-import reverses the previous one (G6, G7)."""
    try:
        start, _ = fy_bounds(fy)
    except ValueError as exc:
        raise OpeningBalanceError(str(exc)) from exc
    ensure_chart(org)
    rows = parse(org, data)
    try:
        postings = opening_postings(rows)
    except PostingError as exc:
        raise OpeningBalanceError(str(exc)) from exc
    entry = sync_source(
        org,
        SourceType.OPENING,
        fy,
        start - timedelta(days=1),
        f"Opening balances FY {fy}",
        postings,
    )
    if entry is not None:
        record(
            org,
            actor=actor,
            entity=entry,
            action="ledger.opening_import",
            after={"fy": fy, "rows": len(rows), "lines": len(postings)},
        )
    return entry
