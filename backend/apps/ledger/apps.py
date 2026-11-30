from django.apps import AppConfig


class LedgerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.ledger"

    def ready(self) -> None:
        from apps.ledger import signals  # noqa: F401
