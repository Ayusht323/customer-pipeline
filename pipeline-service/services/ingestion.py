import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List

import httpx
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models.customer import Customer

logger = logging.getLogger(__name__)

MOCK_SERVER_URL = "http://mock-server:5000"
FETCH_PAGE_SIZE = 50  # how many records to pull per page from Flask


def _parse_customer(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce raw JSON types into Python/SQLAlchemy-friendly types."""
    dob = raw.get("date_of_birth")
    created = raw.get("created_at")
    balance = raw.get("account_balance")

    return {
        "customer_id": raw["customer_id"],
        "first_name": raw["first_name"],
        "last_name": raw["last_name"],
        "email": raw["email"],
        "phone": raw.get("phone"),
        "address": raw.get("address"),
        "date_of_birth": date.fromisoformat(dob) if dob else None,
        "account_balance": Decimal(str(balance)) if balance is not None else None,
        "created_at": datetime.fromisoformat(created.replace("Z", "+00:00")) if created else None,
    }


def fetch_all_customers() -> List[Dict[str, Any]]:
    """
    Auto-paginate through the Flask mock server and return every customer record.
    """
    all_customers: List[Dict[str, Any]] = []
    page = 1

    with httpx.Client(timeout=30.0) as client:
        while True:
            resp = client.get(
                f"{MOCK_SERVER_URL}/api/customers",
                params={"page": page, "limit": FETCH_PAGE_SIZE},
            )
            resp.raise_for_status()
            payload = resp.json()

            batch: List[Dict[str, Any]] = payload.get("data", [])
            all_customers.extend(batch)

            total = payload.get("total", 0)
            fetched_so_far = (page - 1) * FETCH_PAGE_SIZE + len(batch)

            logger.info(
                "Fetched page %d — %d/%d records so far", page, fetched_so_far, total
            )

            if fetched_so_far >= total or not batch:
                break

            page += 1

    return all_customers


def upsert_customers(db: Session, customers: List[Dict[str, Any]]) -> int:
    """
    Upsert a list of customer dicts into PostgreSQL.
    Returns the number of records processed.
    """
    if not customers:
        return 0

    parsed = [_parse_customer(c) for c in customers]

    # PostgreSQL ON CONFLICT DO UPDATE (upsert)
    stmt = insert(Customer).values(parsed)
    stmt = stmt.on_conflict_do_update(
        index_elements=["customer_id"],
        set_={
            col: stmt.excluded[col]
            for col in [
                "first_name",
                "last_name",
                "email",
                "phone",
                "address",
                "date_of_birth",
                "account_balance",
                "created_at",
            ]
        },
    )
    db.execute(stmt)
    db.commit()

    return len(parsed)


def run_ingestion(db: Session) -> Dict[str, Any]:
    """
    Orchestrate a full ingestion run:
      1. Fetch all customers from Flask (handles pagination automatically).
      2. Upsert them into PostgreSQL.
      3. Return a summary dict.
    """
    logger.info("Starting ingestion pipeline …")

    customers = fetch_all_customers()
    logger.info("Total records fetched from Flask: %d", len(customers))

    count = upsert_customers(db, customers)
    logger.info("Ingestion complete. Records processed: %d", count)

    return {"status": "success", "records_processed": count}
