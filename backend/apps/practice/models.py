"""Persistence only. PROJECT_SPECS §16.2: action items from the CA to a client org."""

from django.db import models

from apps.core.models import BaseModel, TenantModel


class ActionItemKind(models.TextChoices):
    SUGGESTION = "suggestion"
    TASK = "task"
    DOCUMENT_REQUEST = "document_request"


class ActionItemStatus(models.TextChoices):
    OPEN = "open"
    DONE = "done"


class ActionItem(TenantModel):
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=ActionItemKind.choices)
    status = models.CharField(
        max_length=10, choices=ActionItemStatus.choices, default=ActionItemStatus.OPEN
    )
    due_date = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        "accounts.User", null=True, on_delete=models.SET_NULL, related_name="+"
    )
    completed_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta(TenantModel.Meta):
        indexes = [models.Index(fields=["org", "status", "due_date"])]

    def __str__(self) -> str:
        return self.title


class ActionItemComment(BaseModel):
    """Scoped through its item: only ever read via an org-scoped ActionItem."""

    action_item = models.ForeignKey(ActionItem, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        "accounts.User", null=True, on_delete=models.SET_NULL, related_name="+"
    )
    body = models.TextField()

    class Meta(BaseModel.Meta):
        ordering = ["created_at"]

    def __str__(self) -> str:
        return self.body[:40]
