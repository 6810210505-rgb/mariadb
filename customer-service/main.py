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


app = FastAPI(title="Customer Service", version="1.0.0")

class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=255)

@app.get("/health")
def health():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        return {"status": "ok", "service": "customer-service"}
    finally:
        conn.close()

@app.post("/customers", status_code=201)
def create_customer(payload: CustomerIn):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO customers (name, email) VALUES (%s, %s)",
                (payload.name, payload.email),
            )
            customer_id = cur.lastrowid
        conn.commit()
        return {"id": customer_id, "name": payload.name, "email": payload.email}
    except Exception:
        conn.rollback()
        raise HTTPException(status_code=500, detail="Could not create customer")
    finally:
        conn.close()

@app.get("/customers/{customer_id}")
def get_customer(customer_id: int):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, email FROM customers WHERE id = %s",
                (customer_id,),
            )
            row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        return row
    finally:
        conn.close()
