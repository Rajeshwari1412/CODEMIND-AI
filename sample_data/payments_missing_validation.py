from fastapi import APIRouter

router = APIRouter()


@router.post("/transfers")
def create_transfer(payload: dict):
    """DEMO SAMPLE: Unvalidated raw dict payload & business logic inside API route."""
    amount = payload["amount"]
    currency = payload.get("currency", "USD")
    recipient = payload["recipient_account"]
    fee = amount * 0.015
    return {
        "status": "queued",
        "recipient": recipient,
        "currency": currency,
        "net_amount": amount - fee,
    }
