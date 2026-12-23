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


app = FastAPI(title="Inventory Service", version="1.0.0")

class StockIn(BaseModel):
    sku: str = Field(min_length=1, max_length=80)
    product_name: str = Field(min_length=1, max_length=150)
    quantity: int = Field(ge=0, le=1000000)

class ReserveIn(BaseModel):
    sku: str
    quantity: int = Field(gt=0, le=10000)

@app.get("/health")
def health():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        return {"status": "ok", "service": "inventory-service"}
    finally:
        conn.close()

@app.post("/inventory/stock", status_code=201)
def stock_item(payload: StockIn):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO inventory (sku, product_name, quantity)
                   VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE
                     product_name = VALUES(product_name),
                     quantity = quantity + VALUES(quantity)""",
                (payload.sku, payload.product_name, payload.quantity),
            )
            cur.execute("SELECT sku, product_name, quantity FROM inventory WHERE sku=%s", (payload.sku,))
            row = cur.fetchone()
        conn.commit()
        return row
    except Exception:
        conn.rollback()
        raise HTTPException(status_code=500, detail="Could not update stock")
    finally:
        conn.close()

@app.get("/inventory/{sku}")
def get_stock(sku: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT sku, product_name, quantity FROM inventory WHERE sku=%s", (sku,))
            row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="SKU not found")
        return row
    finally:
        conn.close()

@app.post("/inventory/reserve")
def reserve(payload: ReserveIn):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT sku, quantity FROM inventory WHERE sku=%s FOR UPDATE", (payload.sku,))
            row = cur.fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="SKU not found")
            if row["quantity"] < payload.quantity:
                raise HTTPException(status_code=409, detail="Insufficient stock")
            cur.execute(
                "UPDATE inventory SET quantity = quantity - %s WHERE sku = %s",
                (payload.quantity, payload.sku),
            )
            cur.execute("SELECT sku, product_name, quantity FROM inventory WHERE sku=%s", (payload.sku,))
            updated = cur.fetchone()
        conn.commit()
        return {"reserved": payload.quantity, "item": updated}
    except HTTPException:
        conn.rollback()
        raise
    except Exception:
        conn.rollback()
        raise HTTPException(status_code=500, detail="Could not reserve inventory")
    finally:
        conn.close()
