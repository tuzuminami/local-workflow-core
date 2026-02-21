"""Sample data builders for local demos and offline tests."""

from __future__ import annotations

import sqlite3
from pathlib import Path


def init_sample_erp_db(db_path: str | Path) -> str:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()

    with sqlite3.connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE erp_orders (
              order_id TEXT PRIMARY KEY,
              customer_id TEXT NOT NULL,
              amount REAL NOT NULL,
              currency TEXT NOT NULL
            );

            CREATE TABLE erp_invoices (
              invoice_id TEXT PRIMARY KEY,
              amount REAL NOT NULL,
              currency TEXT NOT NULL
            );

            CREATE TABLE erp_payments (
              payment_id TEXT PRIMARY KEY,
              invoice_id TEXT NOT NULL,
              amount REAL NOT NULL,
              currency TEXT NOT NULL
            );
            """
        )

        conn.executemany(
            "INSERT INTO erp_orders(order_id, customer_id, amount, currency) VALUES (?, ?, ?, ?)",
            [
                ("ORD-101", "CUST-100", 1000.0, "JPY"),
                ("ORD-102", "CUST-200", 1500.0, "JPY"),
                ("ORD-103", "CUST-300", 500.0, "JPY"),
            ],
        )
        conn.executemany(
            "INSERT INTO erp_invoices(invoice_id, amount, currency) VALUES (?, ?, ?)",
            [
                ("INV-101", 1000.0, "JPY"),
                ("INV-102", 900.0, "JPY"),
                ("INV-103", 500.0, "JPY"),
            ],
        )
        conn.executemany(
            "INSERT INTO erp_payments(payment_id, invoice_id, amount, currency) VALUES (?, ?, ?, ?)",
            [
                ("PAY-101", "INV-101", 1000.0, "JPY"),
                ("PAY-102", "INV-102", 850.0, "JPY"),
                ("PAY-103", "INV-103", 500.0, "JPY"),
            ],
        )
        conn.commit()
    return str(path)

