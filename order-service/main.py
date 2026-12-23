import os
import pymysql
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "mariadb"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "database": os.getenv("DB_NAME", "appdb"),
    "charset": "utf8mb4",
    "cursorclass": pymysql.cursors.DictCursor,
    "connect_timeout": 5,
    "read_timeout": 30,
    "write_timeout": 30,
    "autocommit": False,
}

def get_connection():
    return pymysql.connect(**DB_CONFIG)

import httpx

app = FastAPI(title="Order Service", version="1.0.0")
CUSTOMER_SERVICE_URL = os.getenv("CUSTOMER_SERVICE_URL", "http://customer-service:8000")
INVENTORY_SERVICE_URL = os.getenv("INVENTORY_SERVICE_URL", "http://inventory-service:8000")
HTTP_TIMEOUT = httpx.Timeout(8.0)

class OrderIn(BaseModel):
    customer_id: int = Field(gt=0)
    sku: str = Field(min_length=1, max_length=80)
    quantity: int = Field(gt=0, le=10000)

@app.get("/health")
def health():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        return {"status": "ok", "service": "order-service"}
    finally:
        conn.close()

@app.post("/orders", status_code=201)
def create_order(payload: OrderIn):
    # Real service-to-service HTTP calls. HTTPX auto-instrumentation
    # propagates W3C trace context to both downstream services.
    try:
        with httpx.Client(timeout=HTTP_TIMEOUT) as client:
            customer_response = client.get(
                f"{CUSTOMER_SERVICE_URL}/customers/{payload.customer_id}"
            )
            customer_response.raise_for_status()
            customer = customer_response.json()

            reserve_response = client.post(
                f"{INVENTORY_SERVICE_URL}/inventory/reserve",
                json={"sku": payload.sku, "quantity": payload.quantity},
            )
            reserve_response.raise_for_status()
            inventory_result = reserve_response.json()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        detail = "Customer validation failed" if "/customers/" in str(exc.request.url) else "Inventory reservation failed"
        raise HTTPException(status_code=status, detail=detail)
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Downstream service unavailable")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO orders (customer_id, sku, quantity, status)
                   VALUES (%s, %s, %s, 'created')""",
                (payload.customer_id, payload.sku, payload.quantity),
            )
            order_id = cur.lastrowid
            cur.execute(
                "SELECT id, customer_id, sku, quantity, status, created_at FROM orders WHERE id=%s",
                (order_id,),
            )
            order = cur.fetchone()
        conn.commit()
        return {"order": order, "customer": customer, "inventory": inventory_result}
    except Exception:
        conn.rollback()
        # Note: inventory compensation is intentionally not implemented in
        # this first lab iteration; production would use a saga/outbox pattern.
        raise HTTPException(status_code=500, detail="Could not persist order")
    finally:
        conn.close()

@app.get("/orders/{order_id}")
def get_order(order_id: int):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT id, customer_id, sku, quantity, status, created_at
                   FROM orders WHERE id=%s""",
                (order_id,),
            )
            row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Order not found")
        return row
    finally:
        conn.close()
