"""
Thin wrapper around Khalti's ePayment v2 API.

Public API:
    initiate_payment(payment) → dict with pidx, payment_url, expires_at
    lookup_payment(pidx)      → dict with status, transaction_id, etc.
    map_khalti_status(...)    → our PaymentStatus
    KhaltiError               → raised for any failure

Design:
    - No Django imports at the module level beyond settings (needed for key)
    - No model imports (keeps the service decoupled from the data layer)
    - All amounts at Khalti's API are in PAISA (Rs × 100)
    - Every call has a 10-second timeout
"""

import logging
from decimal import Decimal

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Exception
# ─────────────────────────────────────────────────────────────
class KhaltiError(Exception):
    """
    Raised when Khalti returns an error, network fails, or response
    is malformed. Views catch this and translate to HTTP responses.
    """

    def __init__(self, message, *, status_code=None, response=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code  # Khalti's HTTP status (if any)
        self.response = response  # raw response (dict) if any


# ─────────────────────────────────────────────────────────────
# HTTP helper
# ─────────────────────────────────────────────────────────────
TIMEOUT_SECONDS = 10


def _post(path, json_body):
    """
    POST to Khalti with our secret key.
    Returns parsed JSON dict on success; raises KhaltiError otherwise.
    """
    secret = getattr(settings, "KHALTI_SECRET_KEY", "")
    base = getattr(settings, "KHALTI_API_BASE_URL", "")

    if not secret:
        raise KhaltiError(
            "Khalti secret key not configured. "
            "Ensure .env exists in backend/ with KHALTI_SECRET_KEY set, "
            "and that you're running manage.py from the backend/ directory."
        )
    if not base:
        raise KhaltiError(
            "Khalti API base URL not configured. "
            "Set KHALTI_API_BASE_URL in backend/.env (sandbox: "
            "https://dev.khalti.com/api/v2/)."
        )
    url = base.rstrip("/") + "/" + path.lstrip("/")
    headers = {
        "Authorization": f"Key {secret}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        resp = requests.post(
            url,
            json=json_body,
            headers=headers,
            timeout=TIMEOUT_SECONDS,
        )
    except requests.Timeout:
        raise KhaltiError(f"Khalti timeout after {TIMEOUT_SECONDS}s.")
    except requests.RequestException as exc:
        raise KhaltiError(f"Khalti network error: {exc}")

    # Try to parse JSON
    try:
        data = resp.json()
    except ValueError:
        raise KhaltiError(
            f"Khalti returned non-JSON response (HTTP {resp.status_code}).",
            status_code=resp.status_code,
        )

    if not resp.ok:
        # Khalti uses {detail: "..."} or {error_key: "...", error: "..."}
        msg = (
            data.get("error")
            or data.get("detail")
            or data.get("message")
            or f"Khalti error (HTTP {resp.status_code})."
        )
        raise KhaltiError(msg, status_code=resp.status_code, response=data)

    return data


# ─────────────────────────────────────────────────────────────
# Amount helper
# ─────────────────────────────────────────────────────────────
def rupees_to_paisa(amount):
    """
    Convert a Decimal rupees amount to Khalti's integer paisa.
    Example: Decimal('1500.00') → 150000
    """
    if not isinstance(amount, Decimal):
        amount = Decimal(str(amount))
    return int((amount * 100).quantize(Decimal("1")))


def paisa_to_rupees(paisa):
    """
    Convert Khalti's integer paisa back to Decimal rupees.
    Example: 150000 → Decimal('1500.00')
    """
    return (Decimal(str(paisa)) / 100).quantize(Decimal("0.01"))


# ─────────────────────────────────────────────────────────────
# Initiate
# ─────────────────────────────────────────────────────────────
def initiate_payment(payment):
    """
    Initiate a Khalti payment for the given Payment model instance.

    Reads:
        payment.payment_number  → purchase_order_id
        payment.amount          → converted to paisa
        payment.booking.package.title → purchase_order_name
        payment.tourist         → customer_info

    Returns:
        {
            "pidx": "...",
            "payment_url": "https://test-pay.khalti.com/?pidx=...",
            "expires_at": "...",
            "expires_in": 1800,
            "raw": { full Khalti response }
        }

    Raises:
        KhaltiError
    """
    website = getattr(settings, "KHALTI_WEBSITE_URL", "http://127.0.0.1:8000").rstrip(
        "/"
    )
    return_url = f"{website}/api/v1/payments/khalti/callback/"

    tourist = payment.tourist
    full_name = (
        f"{tourist.first_name or ''} {tourist.last_name or ''}".strip() or tourist.email
    )

    payload = {
        "return_url": return_url,
        "website_url": website,
        "amount": rupees_to_paisa(payment.amount),
        "purchase_order_id": payment.payment_number,
        "purchase_order_name": payment.booking.package.title,
        "customer_info": {
            "name": full_name,
            "email": tourist.email,
            "phone": tourist.phone_number,
        },
    }

    data = _post("epayment/initiate/", payload)

    # Required fields in Khalti response
    for required in ("pidx", "payment_url"):
        if required not in data:
            raise KhaltiError(
                f"Khalti initiate response missing '{required}'.",
                response=data,
            )

    return {
        "pidx": data["pidx"],
        "payment_url": data["payment_url"],
        "expires_at": data.get("expires_at"),
        "expires_in": data.get("expires_in"),
        "raw": data,
    }


# ─────────────────────────────────────────────────────────────
# Lookup
# ─────────────────────────────────────────────────────────────
def lookup_payment(pidx):
    """
    Query Khalti for the current status of a transaction.

    Returns the raw response dict (normalized). Raises KhaltiError on failure.
    """
    if not pidx:
        raise KhaltiError("Cannot lookup without a pidx.")

    data = _post("epayment/lookup/", {"pidx": pidx})

    for required in ("pidx", "status", "total_amount"):
        if required not in data:
            raise KhaltiError(
                f"Khalti lookup response missing '{required}'.",
                response=data,
            )

    return data


# ─────────────────────────────────────────────────────────────
# Status mapping
# ─────────────────────────────────────────────────────────────
def map_khalti_status(khalti_status, current_status=None):
    """
    Map Khalti's status values to our PaymentStatus.

    Khalti values (case-sensitive):
        "Completed"     → SUCCESS
        "Pending"       → PROCESSING
        "Initiated"     → PROCESSING
        "Expired"       → FAILED
        "User canceled" → CANCELLED
        "Refunded"      → REFUNDED
        anything else   → current_status (unchanged) or PENDING
    """
    mapping = {
        "Completed": "SUCCESS",
        "Pending": "PROCESSING",
        "Initiated": "PROCESSING",
        "Expired": "FAILED",
        "User canceled": "CANCELLED",
        "Refunded": "REFUNDED",
    }
    return mapping.get(khalti_status, current_status or "PENDING")
