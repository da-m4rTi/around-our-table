import io

import pytest
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import CommandError

from kitchen.backup import export, restore
from kitchen.models import Asset, Household


@pytest.mark.django_db
def test_backup_includes_assets_without_replaying_work(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    user = User.objects.create_user(username="synthetic")
    hh = Household(pk=1)
    hh.data.update(
        tablet=True,
        jobs=[{"state": "working"}],
        carts={"agent": {"action": "ready"}},
        wishes=[{"text": "Soup"}],
    )
    hh.save()
    photo = Asset.objects.create(
        owner=user.pk, file=ContentFile(b"test-image", name="food.jpg")
    )
    buf = io.BytesIO()
    export(buf)
    assert b"secret" not in buf.getvalue()
    with pytest.raises(CommandError):
        restore(buf)
    hh.delete()
    user.delete()
    pk = photo.pk
    photo.delete()
    restore(buf)
    assert Asset.objects.get(pk=pk).file.read() == b"test-image"
    state = Household.objects.get().data
    assert not state["jobs"] and not state["carts"] and not state["tablet"]
    assert state["wishes"][0]["text"] == "Soup"
    assert User.objects.get().username == "synthetic"
