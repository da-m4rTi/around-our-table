import json

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from kitchen.agents import create
from kitchen.models import Household
from kitchen.planning import Problem


class Command(BaseCommand):
    help = "Provision a single-purpose OAuth client. Redirect stdout once to a private file."

    def add_arguments(self, parser):
        parser.add_argument("name")
        parser.add_argument(
            "scope", nargs="+", choices=list(settings.OAUTH2_PROVIDER["SCOPES"])
        )

    @transaction.atomic
    def handle(self, name, scope, **opts):
        # Serialize provisioning with the admin UI on an existing installation.
        Household.objects.select_for_update().filter(pk=1).only("pk").first()
        try:
            config = create(name, scope)
        except Problem as exc:
            raise CommandError("Use a unique client name and valid scopes.") from exc
        self.stdout.write(json.dumps(config))
