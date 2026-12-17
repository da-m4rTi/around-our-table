import uuid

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
    is_bearer = models.BooleanField(default=False, db_default=False)
    webhook_url = models.URLField(max_length=2048, blank=True)
    webhook_secret = models.TextField(blank=True)


class WebhookDelivery(models.Model):
    class State(models.TextChoices):
        PENDING = "pending"
        WORKING = "working"
        SENT = "sent"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent = models.ForeignKey(
        Agent, on_delete=models.CASCADE, related_name="webhook_deliveries"
    )
    task_id = models.CharField(max_length=100)
    payload = models.JSONField()
    state = models.CharField(
        max_length=10, choices=State.choices, default=State.PENDING
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt = models.DateTimeField()
    locked_until = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=255, blank=True)
    response_code = models.PositiveSmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = (
            models.Index(
                fields=["state", "next_attempt"], name="kitchen_webhook_state_idx"
            ),
        )


class Asset(models.Model):
    file = models.ImageField(upload_to="photos/")
    owner = models.PositiveIntegerField()

    def visible_to(self, data, account):
        return self.owner == account or any(
            r["image"] == f"/api/photo/{self.pk}" for r in data["recipes"]
        )
