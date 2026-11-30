from datetime import date
from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.core.api import OrgScopedViewSet, current_org, require_role
from apps.practice import services
from apps.practice.models import ActionItem
from apps.practice.serializers import (
    ActionItemCommentSerializer,
    ActionItemSerializer,
    ClientOrgCreateSerializer,
    ClientRowSerializer,
)

COMPLETE_ROLES = (Role.CLIENT, Role.OWNER)
COMMENT_ROLES = (Role.OWNER, Role.ACCOUNTANT, Role.REVIEWER, Role.CLIENT)


class CanComment(permissions.BasePermission):
    """Everyone in the org reads the thread; viewers do not write (§16.1)."""

    def has_permission(self, request: Request, view: Any) -> bool:
        if request.method in permissions.SAFE_METHODS:
            return True
        membership = getattr(request, "membership", None)
        return bool(membership and membership.role in COMMENT_ROLES)


class ActionItemViewSet(OrgScopedViewSet):
    """§16.2. Create/edit: owner, accountant (default write_roles). Never deleted."""

    queryset = ActionItem.objects.none()
    serializer_class = ActionItemSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    client_allowed = True

    def get_queryset(self):  # type: ignore[no-untyped-def]
        qs = super().get_queryset().select_related("created_by", "completed_by")  # type: ignore[no-untyped-call]
        if s := self.request.query_params.get("status"):
            qs = qs.filter(status=s)
        return qs

    def perform_create(self, serializer: ActionItemSerializer) -> None:  # type: ignore[override]
        serializer.save(org=current_org(self.request), created_by=self.request.user)

    @extend_schema(request=None, responses=ActionItemSerializer)
    @action(detail=True, methods=["post"], permission_classes=[require_role(*COMPLETE_ROLES)])
    def complete(self, request: Request, pk: str) -> Response:
        item = services.complete_action_item(self.get_object(), request.user)  # type: ignore[arg-type]
        return Response(ActionItemSerializer(item).data)

    @extend_schema(
        request=ActionItemCommentSerializer,
        responses={200: ActionItemCommentSerializer(many=True), 201: ActionItemCommentSerializer},
    )
    @action(
        detail=True, methods=["get", "post"], permission_classes=[CanComment], pagination_class=None
    )
    def comments(self, request: Request, pk: str) -> Response:
        item = self.get_object()
        if request.method == "POST":
            ser = ActionItemCommentSerializer(data=request.data)
            ser.is_valid(raise_exception=True)
            ser.save(action_item=item, author=request.user)
            return Response(ser.data, status=status.HTTP_201_CREATED)
        # ponytail: unpaginated (pagination_class=None) — one item's thread stays short.
        comments = item.comments.select_related("author")
        return Response(ActionItemCommentSerializer(comments, many=True).data)


class PracticeClientsView(APIView):
    """§16.3 GET|POST /api/practice/clients — scoped by the caller's memberships, not one org."""

    @extend_schema(responses=ClientRowSerializer(many=True))
    def get(self, request: Request) -> Response:
        rows = services.client_rows(request.user, date.today())  # type: ignore[arg-type]
        return Response(ClientRowSerializer(rows, many=True).data)

    @extend_schema(request=ClientOrgCreateSerializer, responses={201: ClientRowSerializer})
    def post(self, request: Request) -> Response:
        if not services.can_run_practice(request.user):  # type: ignore[arg-type]
            return Response(
                {"detail": "Only an owner or accountant can add clients."},
                status=status.HTTP_403_FORBIDDEN,
            )
        ser = ClientOrgCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        org = services.create_client_org(request.user, **ser.validated_data)  # type: ignore[arg-type]
        rows = services.client_rows(request.user, date.today())  # type: ignore[arg-type]
        row = next(r for r in rows if r["id"] == org.id)
        return Response(ClientRowSerializer(row).data, status=status.HTTP_201_CREATED)
