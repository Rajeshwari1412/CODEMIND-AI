import sqlite3
from typing import List, Tuple
from pydantic import BaseModel, Field


class InvoiceLookupRequest(BaseModel):
    customer_id: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")


def find_invoices_for_customer(
    conn: sqlite3.Connection, req: InvoiceLookupRequest
) -> List[Tuple[str, float, str]]:
    """DEMO SAMPLE: Clean parameterized SQL with validated Pydantic input."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, amount, status FROM invoices WHERE customer_id = ?",
        (req.customer_id,),
    )
    return cursor.fetchall()
