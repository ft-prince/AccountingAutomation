from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.ledger.views import AccountViewSet, FinancialStatementViewSet, JournalEntryViewSet

router = DefaultRouter()
router.register("ledger/accounts", AccountViewSet, basename="ledger-account")
router.register("ledger/journal", JournalEntryViewSet, basename="ledger-journal")


def _route(url: str, method: str, action: str):  # type: ignore[no-untyped-def]
    return path(url, FinancialStatementViewSet.as_view({method: action}), name=url)


# Included before apps.reporting.urls so these win over its catch-all reports/<slug:name>.
urlpatterns = [
    _route("ledger/trial-balance", "get", "trial_balance"),
    _route("ledger/opening-balances", "post", "opening_balances"),
    _route("reports/pnl-statement", "get", "pnl_statement"),
    _route("reports/balance-sheet", "get", "balance_sheet"),
    _route("reports/cash-flow", "get", "cash_flow"),
    _route("reports/ratios", "get", "ratios"),
    *router.urls,
]
