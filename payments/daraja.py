"""
Thin client around Safaricom's Daraja API (M-Pesa).
Covers OAuth token generation and STK Push (Lipa Na M-Pesa Online).
Credentials are read from environment variables — see README.md.
"""

import base64
from datetime import datetime

import requests
from django.conf import settings


class DarajaError(Exception):
    """Raised when a call to the Daraja API fails or returns an error."""


def _base_url():
    if getattr(settings, "MPESA_ENV", "sandbox") == "production":
        return "https://api.safaricom.co.ke"
    return "https://sandbox.safaricom.co.ke"


def get_access_token():
    """
    Requests an OAuth access token using the Consumer Key/Secret.
    Tokens are short-lived (~1 hour) so this is called fresh each time
    rather than cached.
    """
    consumer_key = settings.MPESA_CONSUMER_KEY
    consumer_secret = settings.MPESA_CONSUMER_SECRET

    if not consumer_key or not consumer_secret:
        raise DarajaError(
            "MPESA_CONSUMER_KEY / MPESA_CONSUMER_SECRET are not configured."
        )

    url = f"{_base_url()}/oauth/v1/generate?grant_type=client_credentials"
    response = requests.get(url, auth=(consumer_key, consumer_secret), timeout=15)

    if response.status_code != 200:
        raise DarajaError(
            f"Failed to obtain Daraja access token: {response.status_code} {response.text}"
        )

    data = response.json()
    access_token = data.get("access_token")
    if not access_token:
        raise DarajaError(f"No access_token in Daraja response: {data}")

    return access_token


def _generate_password(shortcode, passkey, timestamp):
    raw = f"{shortcode}{passkey}{timestamp}"
    return base64.b64encode(raw.encode("utf-8")).decode("utf-8")


def initiate_stk_push(*, phone_number, amount, account_reference, transaction_desc):
    """
    Triggers an STK Push prompt on the user's phone. Returns the parsed
    JSON response, which includes CheckoutRequestID and MerchantRequestID
    needed to match the later async callback back to this transaction.

    phone_number must be in the format 2547XXXXXXXX.
    """
    access_token = get_access_token()

    shortcode = settings.MPESA_SHORTCODE
    passkey = settings.MPESA_PASSKEY
    callback_url = settings.MPESA_CALLBACK_URL

    if not all([shortcode, passkey, callback_url]):
        raise DarajaError(
            "MPESA_SHORTCODE / MPESA_PASSKEY / MPESA_CALLBACK_URL are not configured."
        )

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    password = _generate_password(shortcode, passkey, timestamp)

    url = f"{_base_url()}/mpesa/stkpush/v1/processrequest"
    headers = {"Authorization": f"Bearer {access_token}"}
    payload = {
        "BusinessShortCode": shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": int(amount),
        "PartyA": phone_number,
        "PartyB": shortcode,
        "PhoneNumber": phone_number,
        "CallBackURL": callback_url,
        "AccountReference": account_reference[:12],
        "TransactionDesc": transaction_desc[:13],
    }

    response = requests.post(url, json=payload, headers=headers, timeout=15)

    if response.status_code != 200:
        raise DarajaError(
            f"STK push request failed: {response.status_code} {response.text}"
        )

    return response.json()