import hashlib
import hmac
from urllib.parse import quote_plus
from django.conf import settings

SANDBOX_URL = "https://sandbox.payfast.co.za/eng/process"
PRODUCTION_URL = "https://www.payfast.co.za/eng/process"


def get_payfast_url():
    return SANDBOX_URL if settings.PAYFAST_SANDBOX else PRODUCTION_URL


def _build_query_string(params: dict, pass_phrase: str = "") -> str:
    sorted_params = sorted((k, v) for k, v in params.items() if k != "signature" and v != "")
    parts = [f"{k}={quote_plus(str(v))}" for k, v in sorted_params]
    query = "&".join(parts)
    if pass_phrase:
        query += f"&passphrase={quote_plus(pass_phrase)}"
    return query


def generate_signature(params: dict, pass_phrase: str = "") -> str:
    query = _build_query_string(params, pass_phrase)
    return hashlib.md5(query.encode("utf-8")).hexdigest()


def validate_ipn(params: dict) -> bool:
    received_sig = params.get("signature", "")
    if not received_sig:
        return False
    params_without_sig = {k: v for k, v in params.items() if k != "signature"}
    expected = generate_signature(params_without_sig, settings.PAYFAST_PASSPHRASE or "")
    return hmac.compare_digest(received_sig.lower(), expected.lower())


def build_payfast_params(order, app_url: str) -> dict:
    name_parts = order.customer_name.strip().split()
    first_name = name_parts[0]
    last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else first_name

    params = {
        "merchant_id": settings.PAYFAST_MERCHANT_ID,
        "merchant_key": settings.PAYFAST_MERCHANT_KEY,
        "return_url": f"{app_url}/confirmation/{order.id}/",
        "cancel_url": f"{app_url}/confirmation/{order.id}/?cancelled=true",
        "notify_url": f"{app_url}/payfast/notify/",
        "name_first": first_name,
        "name_last": last_name,
        "email_address": order.customer_email,
        "m_payment_id": str(order.id),
        "amount": f"{order.total_amount:.2f}",
        "item_name": f"{order.event.name} - {order.ticket_type.name}"[:100],
        "item_description": f"{order.quantity} ticket(s) for {order.event.name}"[:255],
    }
    params["signature"] = generate_signature(params, settings.PAYFAST_PASSPHRASE or "")
    return params
