import json
import secrets

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from oauth2_provider.models import Application

from kitchen.models import Agent


class Command(BaseCommand):
    help = "Provision a single-purpose OAuth client. Redirect stdout once to a private file."

    def add_arguments(self, parser):
        parser.add_argument("name")
        parser.add_argument(
            "scope", nargs="+", choices=list(settings.OAUTH2_PROVIDER["SCOPES"])
        )

    @transaction.atomic
    def handle(self, name, scope, **opts):
        if Application.objects.filter(name=name).exists():
            raise CommandError("Use a unique name")
        secret = secrets.token_urlsafe(48)
        app = Application.objects.create(
            name=name,
            client_type="confidential",
            authorization_grant_type="client-credentials",
            client_secret=secret,
        )
        Agent.objects.create(application=app, grants=scope)
        self.stdout.write(
            json.dumps(
                dict(
                    client_id=app.client_id,
                    client_secret=secret,
                    scope=" ".join(scope),
                    token_endpoint=settings.ORIGIN + "/oauth/token",
                    resource=settings.ORIGIN + "/mcp",
                )
            )
        )
