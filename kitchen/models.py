from django.db import models


def initial():
    return dict(
        people=[],
        recipes=[],
        wishes=[],
        weeks={},
        events=[],
        messages=[],
        jobs=[],
        basics=[],
        carts={},
        slots=["Dinner"],
        zone="Europe/Berlin",
        tablet=False,
    )


class Household(models.Model):
    """One transactional aggregate per installation. All writers lock row 1 first."""

    version = models.PositiveBigIntegerField(default=0)
    data = models.JSONField(default=initial)

    @classmethod
    def lock(cls):
        return cls.objects.select_for_update().get(pk=1)

    def commit(self):
        self.version += 1
        self.save(update_fields=["version", "data"])


class Agent(models.Model):
    application = models.OneToOneField(
        "oauth2_provider.Application", on_delete=models.CASCADE
    )
    grants = models.JSONField(default=list)


class Asset(models.Model):
    file = models.ImageField(upload_to="photos/")
    owner = models.PositiveIntegerField()

    def visible_to(self, data, account):
        return self.owner == account or any(
            r["image"] == f"/api/photo/{self.pk}" for r in data["recipes"]
        )
