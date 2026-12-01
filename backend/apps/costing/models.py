from django.db import models

from apps.core.models import TenantModel


class CostCentreKind(models.TextChoices):
    PROJECT = "project"
    DEPARTMENT = "department"
    SITE = "site"
    CLIENT_JOB = "client_job"


class CostCentre(TenantModel):
    """§17: a project, department, site or client job that invoices are tagged to."""

    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30, blank=True)
    kind = models.CharField(
        max_length=20, choices=CostCentreKind.choices, default=CostCentreKind.PROJECT
    )
    is_active = models.BooleanField(
        default=True
    )  # archive instead of delete: tagged invoices keep it

    class Meta(TenantModel.Meta):
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["org", "name"], name="uq_cost_centre_org_name")
        ]

    def __str__(self) -> str:
        return self.name
