# Customer Data Pipeline

A three-service Docker architecture for ingesting, storing, and querying customer data.

```
Flask Mock Server (5000)  →  FastAPI Pipeline (8000)  →  PostgreSQL (5432)
```

---

## Project Structure

```
project-root/
├── docker-compose.yml
├── README.md
├── mock-server/
│   ├── app.py                  # Flask REST API
│   ├── data/customers.json     # 22 customer records
│   ├── Dockerfile
│   └── requirements.txt
└── pipeline-service/
    ├── main.py                 # FastAPI app + all endpoints
    ├── database.py             # SQLAlchemy engine & session
    ├── models/
    │   └── customer.py         # ORM model
    ├── services/
    │   └── ingestion.py        # Fetch + upsert logic
    ├── Dockerfile
    └── requirements.txt
```

---

## Prerequisites

| Tool | Version |
|------|---------|
| Docker Desktop | Latest (running) |
| docker-compose | v2+ |

---

## Quick Start

```bash
# 1. Clone / unzip the project
cd project-root

# 2. Build and start all three services
docker-compose up --build -d

# 3. Wait ~15 seconds for services to become healthy, then verify:
docker-compose ps
```

All three services should show **healthy** or **running**.

---

## Testing

### Flask Mock Server (port 5000)

```bash
# Health check
curl http://localhost:5000/api/health

# All customers (default page=1, limit=10)
curl "http://localhost:5000/api/customers"

# Paginated – page 2, 5 records per page
curl "http://localhost:5000/api/customers?page=2&limit=5"

# Single customer
curl "http://localhost:5000/api/customers/CUST-001"

# Non-existent customer → 404
curl "http://localhost:5000/api/customers/CUST-999"
```

### FastAPI Pipeline Service (port 8000)

```bash
# Health check
curl http://localhost:8000/api/health

# Ingest all customers from Flask into PostgreSQL
curl -X POST http://localhost:8000/api/ingest

# Query customers from the database (paginated)
curl "http://localhost:8000/api/customers?page=1&limit=5"

# Single customer from the database
curl "http://localhost:8000/api/customers/CUST-001"
```

### Interactive API Docs

FastAPI ships with built-in Swagger UI:

```
http://localhost:8000/docs
```

---

## API Reference

### Flask Mock Server

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Service health |
| `/api/customers` | GET | Paginated list (`page`, `limit`) |
| `/api/customers/{id}` | GET | Single customer or 404 |

**Paginated list response:**
```json
{
  "data": [...],
  "total": 22,
  "page": 1,
  "limit": 10,
  "total_pages": 3
}
```

### FastAPI Pipeline Service

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Service health |
| `/api/ingest` | POST | Fetch all from Flask → upsert to DB |
| `/api/customers` | GET | Paginated results from DB |
| `/api/customers/{id}` | GET | Single customer from DB or 404 |

**Ingest response:**
```json
{
  "status": "success",
  "records_processed": 22
}
```

---

## Database Schema

Table: `customers`

| Column | Type | Constraints |
|--------|------|-------------|
| `customer_id` | VARCHAR(50) | PRIMARY KEY |
| `first_name` | VARCHAR(100) | NOT NULL |
| `last_name` | VARCHAR(100) | NOT NULL |
| `email` | VARCHAR(255) | NOT NULL |
| `phone` | VARCHAR(20) | |
| `address` | TEXT | |
| `date_of_birth` | DATE | |
| `account_balance` | DECIMAL(15,2) | |
| `created_at` | TIMESTAMP | |

Tables are created automatically on FastAPI startup via SQLAlchemy.

---

## Design Notes

- **Upsert logic** – `POST /api/ingest` uses PostgreSQL `INSERT … ON CONFLICT DO UPDATE`, so re-running the endpoint is idempotent (safe to call multiple times).
- **Auto-pagination** – the ingestion service loops through all Flask pages automatically, regardless of dataset size.
- **Health-ordered startup** – `docker-compose` uses `condition: service_healthy` so the pipeline service only starts after both Postgres and the mock server are confirmed healthy.
- **No dlt dependency** – the assessment mentions `dlt` but the pipeline is implemented directly with SQLAlchemy + psycopg2 for reliability and zero extra complexity. The upsert logic covers the same ground.

---

## Teardown

```bash
# Stop and remove containers (keeps the postgres volume)
docker-compose down

# Full cleanup including volumes
docker-compose down -v
```
