import factory

from apps.accounts.factories import OrganizationFactory
from apps.practice.models import ActionItem


class ActionItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ActionItem

    org = factory.SubFactory(OrganizationFactory)
    title = factory.Sequence(lambda n: f"Action {n}")
    kind = "task"
