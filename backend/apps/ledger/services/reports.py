"""§15.5 statements and §15.6 ratios. Totals are aggregated in the DB (one row per account, or per
account × month); the pure domain lays them out. §7.1 meta on every response."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import DecimalField, ExpressionWrapper, F, Sum, Value, Window
from django.db.models.functions import Coalesce, TruncMonth

from apps.accounts.models import Organization
from apps.gst.domain.periods import fy_bounds, fy_for_date
from apps.ledger.domain.ratios import ratios
from apps.ledger.domain.statements import (
    AccountInfo,
    Statement,
    balance_sheet,
    cash_flow,
    profit_and_loss,
    trial_balance,
)
from apps.ledger.models import Account, JournalLine
from apps.reporting.services import Period, dso_dpo

ZERO = Decimal("0")
CENT = Decimal("0.01")
MONEY = DecimalField(max_digits=14, decimal_places=2)
SIGNED = ExpressionWrapper(F("debit") - F("credit"), output_field=MONEY)
BASIS = "accrual"  # §15.1
DAY = timedelta(days=1)

Balances = dict[str, Decimal]


def _m(v: Decimal) -> str:
    return str(v.quantize(CENT))


@dataclass(frozen=True)
class Column:
    key: str
    label: str
    start: date
    end: date


def _month_end(first: date) -> date:
    nxt = date(first.year + first.month // 12, first.month % 12 + 1, 1)
    return nxt - DAY


def month_column(month: str) -> Column:
    """ "2026-05" → May 2026."""
    try:
        first = date.fromisoformat(f"{month}-01")
    except ValueError as exc:
        raise ValueError(f"month must be YYYY-MM, got {month!r}") from exc
    return Column(month, first.strftime("%b %Y"), first, _month_end(first))


def fy_months(fy: str, today: date) -> list[Column]:
    """Every month of the FY, stopping at the month containing `today` for the current FY."""
    start, end = fy_bounds(fy)
    cols: list[Column] = []
    first = start
    while first <= end and (first <= today or not cols):
        cols.append(month_column(first.strftime("%Y-%m")))
        first = cols[-1].end + DAY
    return cols


def _meta(org: Organization, start: date, end: date) -> dict[str, Any]:
    return Period(start, end, BASIS).meta(org)


def _lines(org: Organization) -> Any:
    return JournalLine.objects.filter(entry__org=org)


def accounts(org: Organization) -> list[AccountInfo]:
    return [
        AccountInfo(str(r["id"]), r["code"], r["name"], r["group"])
        for r in Account.objects.for_org(org).values("id", "code", "name", "group")
    ]


def balances_at(org: Organization, as_of: date) -> Balances:
    rows = _lines(org).filter(entry__date__lte=as_of).values("account_id").annotate(v=Sum(SIGNED))
    return {str(r["account_id"]): r["v"] for r in rows}


def monthly_movements(org: Organization, start: date, end: date) -> dict[date, Balances]:
    rows = (
        _lines(org)
        .filter(entry__date__range=(start, end))
        .annotate(m=TruncMonth("entry__date"))
        .values("m", "account_id")
        .annotate(v=Sum(SIGNED))
    )
    out: dict[date, Balances] = {}
    for r in rows:
        out.setdefault(r["m"], {})[str(r["account_id"])] = r["v"]
    return out


def _add(*maps: Mapping[str, Decimal]) -> Balances:
    out: Balances = {}
    for m in maps:
        for k, v in m.items():
            out[k] = out.get(k, ZERO) + v
    return out


def _cumulative(opening: Balances, months: Sequence[Balances]) -> list[Balances]:
    out: list[Balances] = []
    running = opening
    for m in months:
        running = _add(running, m)
        out.append(running)
    return out


def _statement_json(stmt: Statement, cols: Sequence[Column]) -> dict[str, Any]:
    def line(r: Any) -> dict[str, Any]:
        return {
            "key": r.key,
            "label": r.label,
            "account_id": r.account_id,
            "code": r.code,
            "amounts": [_m(v) for v in r.amounts],
        }

    return {
        "columns": [{"key": c.key, "label": c.label, "from": c.start, "to": c.end} for c in cols],
        "sections": [
            {
                "key": s.key,
                "label": s.label,
                "rows": [line(r) for r in s.rows],
                "total": [_m(v) for v in s.total],
            }
            for s in stmt.sections
        ],
        "totals": [line(t) for t in stmt.totals],
    }


def _columns(fy: str | None, month: str | None, today: date) -> list[Column]:
    if month:
        return [month_column(month)]
    return fy_months(fy or fy_for_date(today), today)


def _with_total(cols: list[Column]) -> list[Column]:
    if len(cols) == 1:
        return cols
    return [*cols, Column("total", "Total", cols[0].start, cols[-1].end)]


# --- reports ------------------------------------------------------------------------


def trial_balance_report(org: Organization, as_of: date) -> dict[str, Any]:
    tb = trial_balance(accounts(org), balances_at(org, as_of))
    return {
        "as_of": as_of,
        "rows": [
            {
                "account_id": r.account.id,
                "code": r.account.code,
                "name": r.account.name,
                "group": r.account.group,
                "debit": _m(r.debit),
                "credit": _m(r.credit),
            }
            for r in tb.rows
        ],
        "totals": {"debit": _m(tb.debit), "credit": _m(tb.credit)},
        "meta": _meta(org, fy_bounds(fy_for_date(as_of))[0], as_of),
    }


def pnl_statement(
    org: Organization, fy: str | None, month: str | None, today: date
) -> dict[str, Any]:
    cols = _columns(fy, month, today)
    start, end = cols[0].start, cols[-1].end
    monthly = monthly_movements(org, start, end)
    movements = [monthly.get(c.start, {}) for c in cols]
    if len(cols) > 1:
        movements.append(_add(*movements))
    cols = _with_total(cols)
    stmt = profit_and_loss(accounts(org), movements)
    return {**_statement_json(stmt, cols), "meta": _meta(org, start, end)}


def balance_sheet_report(
    org: Organization, as_of: date | None, fy: str | None, today: date
) -> dict[str, Any]:
    if fy:
        cols = fy_months(fy, today)
        start = cols[0].start
        opening = balances_at(org, start - DAY)
        monthly = monthly_movements(org, start, cols[-1].end)
        columns = _cumulative(opening, [monthly.get(c.start, {}) for c in cols])
        cols = [Column(c.end.isoformat(), f"As at {c.end:%d %b %Y}", c.start, c.end) for c in cols]
    else:
        d = as_of or today
        start = fy_bounds(fy_for_date(d))[0]
        cols = [Column(d.isoformat(), f"As at {d:%d %b %Y}", start, d)]
        columns = [balances_at(org, d)]
    stmt = balance_sheet(accounts(org), columns)
    return {**_statement_json(stmt, cols), "meta": _meta(org, start, cols[-1].end)}


def cash_flow_report(
    org: Organization, fy: str | None, month: str | None, today: date
) -> dict[str, Any]:
    cols = _columns(fy, month, today)
    start, end = cols[0].start, cols[-1].end
    opening = balances_at(org, start - DAY)
    monthly = monthly_movements(org, start, end)
    closings = _cumulative(opening, [monthly.get(c.start, {}) for c in cols])
    openings = [opening, *closings[:-1]]
    if len(cols) > 1:
        openings.append(opening)
        closings.append(closings[-1])
    cols = _with_total(cols)
    stmt = cash_flow(accounts(org), openings, closings)
    return {**_statement_json(stmt, cols), "meta": _meta(org, start, end)}


def ratios_report(org: Organization, as_of: date) -> dict[str, Any]:
    fy_start = fy_bounds(fy_for_date(as_of))[0]
    accts = accounts(org)
    closing = balances_at(org, as_of)
    fy_opening = balances_at(org, fy_start - DAY)
    fytd = monthly_movements(org, fy_start, as_of)
    period = Period(fy_start, as_of, BASIS)
    days = dso_dpo(org, period, as_of)
    return {
        "as_of": as_of,
        "ratios": [
            {
                "key": r.key,
                "label": r.label,
                "value": None if r.value is None else str(r.value),
                "unit": r.unit,
                "formula": r.formula,
            }
            for r in ratios(accts, closing, fy_opening, _add(*fytd.values()))
        ],
        "dso_days": days["dso_days"],
        "dpo_days": days["dpo_days"],
        "meta": period.meta(org),
    }


def account_statement(
    org: Organization, account: Account, start: date, end: date
) -> dict[str, Any]:
    """Every line in [start, end] with a running balance (signed: + debit, − credit)."""
    before = _lines(org).filter(account=account, entry__date__lt=start)
    opening = before.aggregate(v=Coalesce(Sum(SIGNED), Value(ZERO), output_field=MONEY))["v"]
    order = [F("entry__date").asc(), F("entry__created_at").asc(), F("id").asc()]
    # ponytail: unpaginated; fine to a few thousand lines per account per period.
    in_period = _lines(org).filter(account=account, entry__date__range=(start, end))
    rows = (
        in_period.select_related("entry")
        .annotate(running=Window(Sum(SIGNED), order_by=order))
        .order_by(*order)
    )
    totals = in_period.aggregate(
        dr=Coalesce(Sum("debit"), Value(ZERO), output_field=MONEY),
        cr=Coalesce(Sum("credit"), Value(ZERO), output_field=MONEY),
    )
    return {
        "account": {
            "id": str(account.pk),
            "code": account.code,
            "name": account.name,
            "group": account.group,
            "nature": account.nature,
        },
        "opening_balance": _m(opening),
        "lines": [
            {
                "id": str(r.pk),
                "entry_id": str(r.entry_id),
                "date": r.entry.date,
                "narration": r.entry.narration,
                "source_type": r.entry.source_type,
                "source_id": r.entry.source_id,
                "kind": r.entry.kind,
                "debit": _m(r.debit),
                "credit": _m(r.credit),
                "balance": _m(opening + r.running),
            }
            for r in rows
        ],
        "totals": {"debit": _m(totals["dr"]), "credit": _m(totals["cr"])},
        "closing_balance": _m(opening + totals["dr"] - totals["cr"]),
        "meta": _meta(org, start, end),
    }
