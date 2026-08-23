from django.contrib import admin

from .models import PaymentTransaction


@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    list_display = ("registration", "phone_number", "amount", "result_code", "mpesa_receipt_number", "created_at")
    list_filter = ("result_code",)
    search_fields = ("checkout_request_id", "merchant_request_id", "mpesa_receipt_number", "phone_number")
    readonly_fields = ("raw_callback_payload",)