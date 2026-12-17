import json
import urllib.request


def fetch_settlement_batch(batch_url: str):
    """DEMO SAMPLE: Missing timeout and missing exception handling around external HTTP call."""
    with urllib.request.urlopen(batch_url) as resp:
        data = resp.read().decode("utf-8")
    return json.loads(data)
