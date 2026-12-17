import sqlite3


def get_invoice_by_customer(customer_id: str):
    """DEMO SAMPLE: Demonstrates unsafe SQL string concatenation."""
    conn = sqlite3.connect("payments.db")
    cursor = conn.cursor()
    query = "SELECT id, amount, status FROM invoices WHERE customer_id = '" + customer_id + "'"
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()
    return rows
