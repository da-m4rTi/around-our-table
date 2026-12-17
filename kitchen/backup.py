"""Portable household snapshot. No sessions, agent credentials or pending external writes."""

import json
from zipfile import ZIP_DEFLATED, ZipFile

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import CommandError
from django.core.management.color import no_style
from django.db import connection, transaction

from .models import Agent, Asset, Household


@transaction.atomic
def export(stream):
    h = Household.lock()
    accounts = list(User.objects.values("id", "username", "password", "is_active"))
    data = h.data
    # Keep family-owned content and history. Re-establish every integration explicitly.
    data.update(carts={}, jobs=[], tablet=False)
    assets = list(Asset.objects.all())
    with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr(
            "household.json",
            json.dumps(
                dict(
                    schema=1,
                    accounts=accounts,
                    version=h.version,
                    data=data,
                    photos=[dict(id=a.pk, owner=a.owner) for a in assets],
                )
            ),
        )
        for asset in assets:
            with asset.file.open() as picture:
                archive.writestr(f"photos/{asset.pk}.jpg", picture.read())


@transaction.atomic
def restore(stream):
    if any(model.objects.exists() for model in (Household, Asset, User, Agent)):
        raise CommandError(
            "Restore requires a new installation with an empty database."
        )
    with ZipFile(stream) as archive:
        if archive.testzip() is not None:
            raise CommandError("Invalid archive.")
        state = json.loads(archive.read("household.json"))
        if state["schema"] != 1:
            raise CommandError("Incompatible snapshot.")
        for account in state["accounts"]:
            User.objects.create(
                id=account["id"],
                username=account["username"],
                password=account["password"],
                is_active=account["is_active"],
            )
        for photo in state["photos"]:
            ident = int(photo["id"])
            Asset.objects.create(
                id=ident,
                owner=photo["owner"],
                file=ContentFile(
                    archive.read(f"photos/{ident}.jpg"), name=f"{ident}.jpg"
                ),
            )
        with connection.cursor() as cur:
            for sql in connection.ops.sequence_reset_sql(no_style(), [Asset, User]):
                cur.execute(sql)
        data = state["data"]
        data.update(carts={}, jobs=[], tablet=False)
        Household.objects.create(pk=1, version=state["version"] + 1, data=data)
