from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from events.models import Registration
from events.serializers import RegistrationSerializer

from .daraja import DarajaError, initiate_stk_push
from .models import PaymentTransaction
from .serializers import InitiatePaymentSerializer, PaymentTransactionSerializer


class InitiatePaymentView(generics.GenericAPIView):
    """
    POST /api/registrations/<id>/pay/

    Using GenericAPIView + serializer_class (rather than a plain function
    view) means the DRF browsable API renders an actual labeled
    "phone_number" input field, instead of a raw JSON textarea.
    """

    serializer_class = InitiatePaymentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_registration(self):
        return get_object_or_404(
            Registration, id=self.kwargs["registration_id"], user=self.request.user
        )

    def post(self, request, *args, **kwargs):
        registration = self.get_registration()

        if not registration.event.is_paid:
            return Response(
                {"detail": "This event does not require payment."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if registration.payment_status == Registration.PaymentStatus.PAID:
            return Response(
                {"detail": "This registration has already been paid for."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if registration.status == Registration.Status.CANCELLED:
            return Response(
                {"detail": "This registration has been cancelled."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone_number = serializer.validated_data["phone_number"]

        try:
            daraja_response = initiate_stk_push(
                phone_number=phone_number,
                amount=registration.event.price,
                account_reference=f"EVT{registration.event.id}",
                transaction_desc=f"Event {registration.event.id}",
            )
        except DarajaError as exc:
            return Response(
                {"detail": f"Failed to initiate M-Pesa payment: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        checkout_request_id = daraja_response.get("CheckoutRequestID", "")
        merchant_request_id = daraja_response.get("MerchantRequestID", "")

        with transaction.atomic():
            txn = PaymentTransaction.objects.create(
                registration=registration,
                phone_number=phone_number,
                amount=registration.event.price,
                checkout_request_id=checkout_request_id,
                merchant_request_id=merchant_request_id,
            )
            registration.mpesa_checkout_request_id = checkout_request_id
            registration.mpesa_merchant_request_id = merchant_request_id
            registration.payment_status = Registration.PaymentStatus.PENDING
            registration.save(
                update_fields=[
                    "mpesa_checkout_request_id",
                    "mpesa_merchant_request_id",
                    "payment_status",
                ]
            )

        return Response(
            {
                "detail": "STK push sent. Check your phone to complete payment.",
                "transaction": PaymentTransactionSerializer(txn).data,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class PaymentStatusView(generics.GenericAPIView):
    """
    GET /api/registrations/<id>/payment-status/
    Lets the frontend/user poll for the outcome of a triggered payment.
    """

    serializer_class = RegistrationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        registration = get_object_or_404(
            Registration, id=self.kwargs["registration_id"], user=request.user
        )
        latest_txn = registration.transactions.first()

        return Response(
            {
                "registration": RegistrationSerializer(registration).data,
                "latest_transaction": (
                    PaymentTransactionSerializer(latest_txn).data
                    if latest_txn
                    else None
                ),
            }
        )


def _extract_callback_metadata(stk_callback):
    """
    Daraja's success payload nests values in a list of {Name, Value}
    dicts under CallbackMetadata.Item. Flatten that into a plain dict.
    """
    metadata = stk_callback.get("CallbackMetadata", {}).get("Item", [])
    return {item.get("Name"): item.get("Value") for item in metadata if "Name" in item}


class MpesaCallbackView(APIView):
    """
    POST /api/mpesa/callback/

    Public endpoint Safaricom calls asynchronously. This stays a plain
    APIView (no serializer_class): the payload is Safaricom's fixed,
    deeply nested JSON structure, not a flat set of fields a person
    would fill in via a form, so there's nothing meaningful to render
    as labeled inputs - the browsable API will still show a raw JSON
    textarea here, which is what you want for manual testing this one.
    """

    permission_classes = [permissions.AllowAny]

    def post(self, request, *args, **kwargs):
        body = request.data.get("Body", {})
        stk_callback = body.get("stkCallback", {})

        checkout_request_id = stk_callback.get("CheckoutRequestID")
        result_code = stk_callback.get("ResultCode")
        result_desc = stk_callback.get("ResultDesc", "")

        if not checkout_request_id:
            return Response({"ResultCode": 0, "ResultDesc": "Accepted"})

        try:
            txn = PaymentTransaction.objects.select_related(
                "registration", "registration__event"
            ).get(checkout_request_id=checkout_request_id)
        except PaymentTransaction.DoesNotExist:
            return Response({"ResultCode": 0, "ResultDesc": "Accepted"})

        if txn.result_code is not None:
            return Response({"ResultCode": 0, "ResultDesc": "Already processed"})

        registration = txn.registration

        with transaction.atomic():
            txn.result_code = result_code
            txn.result_description = result_desc
            txn.raw_callback_payload = request.data

            if result_code == 0:
                metadata = _extract_callback_metadata(stk_callback)
                receipt_number = metadata.get("MpesaReceiptNumber", "")
                amount = metadata.get("Amount")

                txn.mpesa_receipt_number = receipt_number
                txn.save()

                registration.payment_status = Registration.PaymentStatus.PAID
                registration.amount_paid = amount
                registration.payment_reference = receipt_number

                if not registration.event.is_full:
                    registration.status = Registration.Status.CONFIRMED
                    registration.save(update_fields=[
                        "status", "payment_status", "amount_paid", "payment_reference",
                    ])
                else:
                    registration.save(update_fields=[
                        "payment_status", "amount_paid", "payment_reference",
                    ])
            else:
                txn.save()
                registration.payment_status = Registration.PaymentStatus.FAILED
                registration.save(update_fields=["payment_status"])

        return Response({"ResultCode": 0, "ResultDesc": "Accepted"})