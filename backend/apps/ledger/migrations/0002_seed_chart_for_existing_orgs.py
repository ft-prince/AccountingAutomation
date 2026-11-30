"""§15.3: seed the chart of accounts for organisations that existed before the ledger.
New organisations are seeded by apps.ledger.signals. Additive only; reverse is a no-op."""

from django.db import migrations

from apps.ledger.domain.chart import GROUP_BY_KEY, SEED_ACCOUNTS


def seed(apps, schema_editor):  # type: ignore[no-untyped-def]
    Organization = apps.get_model("accounts", "Organization")
    Account = apps.get_model("ledger", "Account")
    rows = []
    for org_id in Organization.objects.values_list("id", flat=True):
        for s in SEED_ACCOUNTS:
            g = GROUP_BY_KEY[s.group]
            rows.append(
                Account(
                    org_id=org_id,
                    code=s.code,
                    name=s.name,
                    group=g.key,
                    nature=g.nature.value,
                    cashflow_class=g.cashflow_class.value,
                    is_system=True,
                )
            )
    Account.objects.bulk_create(rows, ignore_conflicts=True)


class Migration(migrations.Migration):
    dependencies = [("ledger", "0001_initial")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
