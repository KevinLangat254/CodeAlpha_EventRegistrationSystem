from django.urls import path

from .views import InitiatePaymentView, MpesaCallbackView, PaymentStatusView

urlpatterns = [
    path(
        "registrations/<int:registration_id>/pay/",
        InitiatePaymentView.as_view(),
        name="initiate-payment",
    ),
    path(
        "registrations/<int:registration_id>/payment-status/",
        PaymentStatusView.as_view(),
        name="payment-status",
    ),
    path("mpesa/callback/", MpesaCallbackView.as_view(), name="mpesa-callback"),
]