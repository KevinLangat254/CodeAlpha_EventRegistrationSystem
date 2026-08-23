from rest_framework import serializers

from .models import PaymentTransaction


class InitiatePaymentSerializer(serializers.Serializer):
    phone_number = serializers.RegexField(
        regex=r"^2547\d{8}$",
        error_messages={"invalid": "phone_number must be in the format 2547XXXXXXXX."},
    )


class PaymentTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentTransaction
        fields = [
            "id", "phone_number", "amount", "checkout_request_id",
            "merchant_request_id", "result_code", "result_description",
            "mpesa_receipt_number", "created_at", "updated_at",
        ]
        read_only_fields = fields