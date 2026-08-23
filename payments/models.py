from django.db import models

from events.models import Registration


class PaymentTransaction(models.Model):
    """
    Audit log of every M-Pesa STK Push request and its eventual callback
    result, for a given Registration. Kept separate from Registration so
    a user can retry a failed payment without losing history.
    """

    registration = models.ForeignKey(
        Registration, on_delete=models.CASCADE, related_name="transactions"
    )

    phone_number = models.CharField(
        max_length=15, help_text="MSISDN the STK push was sent to, format 2547XXXXXXXX"
    )
    amount = models.DecimalField(max_digits=8, decimal_places=2)

    checkout_request_id = models.CharField(max_length=50, blank=True)
    merchant_request_id = models.CharField(max_length=50, blank=True)

    result_code = models.IntegerField(
        null=True, blank=True, help_text="0 = success; any other value = failure."
    )
    result_description = models.CharField(max_length=255, blank=True)
    mpesa_receipt_number = models.CharField(max_length=50, blank=True)

    raw_callback_payload = models.JSONField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Txn for {self.registration} - {self.checkout_request_id or 'no checkout id'}"

    @property
    def is_successful(self):
        return self.result_code == 0