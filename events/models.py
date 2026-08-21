from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Event(models.Model):
    """A single event that users can register to attend."""

    title = models.CharField(max_length=200)
    description = models.TextField()
    location = models.CharField(max_length=255)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    capacity = models.PositiveIntegerField(
        help_text="Maximum number of confirmed attendees."
    )
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organized_events",
    )

    is_paid = models.BooleanField(default=False)
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Ticket price in KES. Required when is_paid=True.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_time"]

    def __str__(self):
        return self.title

    def clean(self):
        """Keep is_paid and price consistent with each other."""
        if self.is_paid and (self.price is None or self.price <= 0):
            raise ValidationError(
                "Paid events must have a price greater than zero."
            )
        if not self.is_paid and self.price is not None:
            raise ValidationError(
                "Free events (is_paid=False) must not have a price set."
            )
        if self.end_time <= self.start_time:
            raise ValidationError("end_time must be after start_time.")

    def save(self, *args, **kwargs):
        # Ensure model-level validation always runs, even outside forms/DRF.
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def confirmed_count(self):
        return self.registrations.filter(status=Registration.Status.CONFIRMED).count()

    @property
    def spots_remaining(self):
        return max(self.capacity - self.confirmed_count, 0)

    @property
    def is_full(self):
        return self.spots_remaining <= 0


class Registration(models.Model):
    """Links a User to an Event and tracks attendance + payment state."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentStatus(models.TextChoices):
        NOT_REQUIRED = "not_required", "Not required"
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="registrations"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="registrations",
    )

    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.NOT_REQUIRED,
    )

    amount_paid = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )
    payment_reference = models.CharField(max_length=50, blank=True)

    # Populated once an M-Pesa STK push has been triggered for this
    # registration; used to match the async callback back to this record.
    mpesa_checkout_request_id = models.CharField(max_length=50, blank=True)
    mpesa_merchant_request_id = models.CharField(max_length=50, blank=True)

    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-registered_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"], name="unique_event_registration"
            )
        ]

    def __str__(self):
        return f"{self.user} -> {self.event} ({self.status})"
