"""HTTP only. /api/ledger/* and the §15.5 statements under /api/reports/. Every viewset is an
OrgScopedViewSet so the §12 tenancy walk covers it."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import DecimalField, ExpressionWrapper, F, Prefetch, Q, Sum, Value
from django.db.models.functions import Coalesce
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api import OrgScopedViewSet, current_org
from apps.core.pagination import DefaultCursorPagination
from apps.gst.domain.periods import fy_bounds, fy_for_date
from apps.ledger import serializers as s
from apps.ledger.models import Account, JournalEntry, JournalLine
from apps.ledger.services import reports
from apps.ledger.services.opening import OpeningBalanceError, import_opening_balances

MONEY = DecimalField(max_digits=14, decimal_places=2)
OPENING_CSV_MAX_BYTES = 1_000_000


def _date(request: Request, name: str, default: date) -> date:
    raw = request.query_params.get(name)
    if not raw:
        return default
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValidationError({name: "Use YYYY-MM-DD."}) from exc


def _guard(fn: Any, *args: Any) -> dict[str, Any]:
    """Malformed fy / month → 400, not 500."""
    try:
        result: dict[str, Any] = fn(*args)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    return result


DATE_PARAMS = [
    OpenApiParameter("from", str, description="YYYY-MM-DD; default FY start"),
    OpenApiParameter("to", str, description="YYYY-MM-DD; default today"),
]
FY_MONTH_PARAMS = [
    OpenApiParameter("fy", str, description='FY label "2026-27"; monthly columns + total'),
    OpenApiParameter("month", str, description="YYYY-MM; a single month (overrides fy)"),
]
AS_OF = OpenApiParameter("as_of", str, description="YYYY-MM-DD; default today")


class AccountCursorPagination(DefaultCursorPagination):
    ordering = "code"


class AccountViewSet(OrgScopedViewSet):
    """Chart of accounts with all-time balances; per-account statement with running balance."""

    queryset = Account.objects.none()
    serializer_class = s.AccountSerializer
    pagination_class = AccountCursorPagination
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):  # type: ignore[no-untyped-def]
        signed = ExpressionWrapper(F("lines__debit") - F("lines__credit"), output_field=MONEY)
        qs = (
            super()
            .get_queryset()
            .annotate(balance=Coalesce(Sum(signed), Value(Decimal("0")), output_field=MONEY))
        )
        p = self.request.query_params
        if v := p.get("group"):
            qs = qs.filter(group=v)
        if v := p.get("q"):
            qs = qs.filter(Q(name__icontains=v) | Q(code__icontains=v))
        return qs

    @extend_schema(
        parameters=[
            OpenApiParameter("group", str, description="Filter by §15.2 group"),
            OpenApiParameter("q", str, description="Name or code contains"),
        ]
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().list(request, *args, **kwargs)

    @extend_schema(parameters=DATE_PARAMS, responses=s.AccountStatementSerializer)
    @action(detail=True, methods=["get"])
    def statement(self, request: Request, pk: str) -> Response:
        account = self.get_object()
        today = date.today()
        start = _date(request, "from", fy_bounds(fy_for_date(today))[0])
        end = _date(request, "to", today)
        if start > end:
            raise ValidationError("from must be on or before to")
        data = reports.account_statement(current_org(request), account, start, end)
        return Response(s.AccountStatementSerializer(data).data)


class JournalEntryViewSet(OrgScopedViewSet):
    queryset = JournalEntry.objects.none()
    serializer_class = s.JournalEntrySerializer
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):  # type: ignore[no-untyped-def]
        qs = (
            super()
            .get_queryset()
            .prefetch_related(
                Prefetch("lines", queryset=JournalLine.objects.select_related("account"))
            )
        )
        p = self.request.query_params
        if v := p.get("source_type"):
            qs = qs.filter(source_type=v)
        if v := p.get("source_id"):
            qs = qs.filter(source_id=v)
        if v := p.get("account"):
            qs = qs.filter(lines__account_id=v).distinct()
        if p.get("from"):
            qs = qs.filter(date__gte=_date(self.request, "from", date.min))
        if p.get("to"):
            qs = qs.filter(date__lte=_date(self.request, "to", date.max))
        return qs

    @extend_schema(
        parameters=[
            OpenApiParameter("source_type", str, enum=["invoice", "payment", "opening"]),
            OpenApiParameter("source_id", str),
            OpenApiParameter("account", str, description="Entries touching this account id"),
            *DATE_PARAMS,
        ]
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().list(request, *args, **kwargs)


class FinancialStatementViewSet(OrgScopedViewSet):
    """§15.5 / §15.6. No model of its own: actions only, routed explicitly in urls.py."""

    queryset = Account.objects.none()
    serializer_class = s.StatementSerializer
    # §16.1: clients read their own statements; the opening-balance POST still needs WRITE_ROLES.
    client_allowed = True
    http_method_names = ["get", "post", "head", "options"]
    parser_classes = [MultiPartParser]

    @extend_schema(parameters=[AS_OF], responses=s.TrialBalanceSerializer)
    def trial_balance(self, request: Request) -> Response:
        data = reports.trial_balance_report(
            current_org(request), _date(request, "as_of", date.today())
        )
        return Response(s.TrialBalanceSerializer(data).data)

    @extend_schema(
        request=s.OpeningBalanceUploadSerializer,
        responses={200: s.OpeningBalanceResultSerializer},
    )
    def opening_balances(self, request: Request) -> Response:
        """§15.4 G6. Owner/accountant only (OrgScopedViewSet write roles)."""
        ser = s.OpeningBalanceUploadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        upload = ser.validated_data["file"]
        if upload.size > OPENING_CSV_MAX_BYTES:
            raise ValidationError({"file": "Opening-balance CSV is larger than 1 MB."})
        try:
            entry = import_opening_balances(
                current_org(request),
                ser.validated_data["fy"],
                upload.read(),
                actor=request.user,
            )
        except OpeningBalanceError as exc:
            raise ValidationError(str(exc)) from exc
        return Response(
            s.OpeningBalanceResultSerializer({"entry": entry, "changed": bool(entry)}).data
        )

    @extend_schema(parameters=FY_MONTH_PARAMS, responses=s.StatementSerializer)
    def pnl_statement(self, request: Request) -> Response:
        p = request.query_params
        data = _guard(
            reports.pnl_statement, current_org(request), p.get("fy"), p.get("month"), date.today()
        )
        return Response(s.StatementSerializer(data).data)

    @extend_schema(
        parameters=[
            AS_OF,
            OpenApiParameter("fy", str, description="FY label; month-end columns (wins)"),
        ],
        responses=s.StatementSerializer,
    )
    def balance_sheet(self, request: Request) -> Response:
        as_of = _date(request, "as_of", date.today())
        data = _guard(
            reports.balance_sheet_report,
            current_org(request),
            as_of,
            request.query_params.get("fy"),
            date.today(),
        )
        return Response(s.StatementSerializer(data).data)

    @extend_schema(parameters=FY_MONTH_PARAMS, responses=s.StatementSerializer)
    def cash_flow(self, request: Request) -> Response:
        p = request.query_params
        data = _guard(
            reports.cash_flow_report,
            current_org(request),
            p.get("fy"),
            p.get("month"),
            date.today(),
        )
        return Response(s.StatementSerializer(data).data)

    @extend_schema(parameters=[AS_OF], responses=s.RatiosSerializer)
    def ratios(self, request: Request) -> Response:
        data = reports.ratios_report(current_org(request), _date(request, "as_of", date.today()))
        return Response(s.RatiosSerializer(data).data)
