STRIPE_LIVE_SECRET = "sk_live_example_demo_placeholder_only_not_real"
INTERNAL_WEBHOOK_SIGNING_TOKEN = "whsec_demo_hardcoded_secret_example"


def get_gateway_headers():
    """DEMO SAMPLE: Hardcoded configuration/secret values instead of env vars."""
    return {
        "Authorization": f"Bearer {STRIPE_LIVE_SECRET}",
        "X-Webhook-Token": INTERNAL_WEBHOOK_SIGNING_TOKEN,
    }
