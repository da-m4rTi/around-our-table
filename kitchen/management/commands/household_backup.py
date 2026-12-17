import shutil
import sys
import tempfile

from django.core.management.base import BaseCommand

from kitchen.backup import export, restore


class Command(BaseCommand):
    help = "Export or restore a trusted local household archive via stdout/stdin."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["export", "restore"])

    def handle(self, action, **kw):
        if action == "export":
            export(sys.stdout.buffer)
        else:
            with tempfile.SpooledTemporaryFile(max_size=10 * 1024 * 1024) as archive:
                shutil.copyfileobj(sys.stdin.buffer, archive)
                archive.seek(0)
                restore(archive)
            self.stdout.write("Household restored. Reconnect agents and sign in again.")
