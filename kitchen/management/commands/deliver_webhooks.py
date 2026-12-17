import time

from django.core.management.base import BaseCommand

from kitchen.webhooks import deliver_one


class Command(BaseCommand):
    help = "Deliver queued agent webhooks"

    def handle(self, *args, **options):
        while True:
            if not deliver_one():
                time.sleep(1)
