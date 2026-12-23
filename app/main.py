import os
import random
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://order-service:8000")
CUSTOMER_SERVICE_URL = os.getenv("CUSTOMER_SERVICE_URL", "http://customer-service:8000")
INVENTORY_SERVICE_URL = os.getenv("INVENTORY_SERVICE_URL", "http://inventory-service:8000")
TIMEOUT = httpx.Timeout(10.0)

app = FastAPI(
    title="Microservices API Gateway",
    description="Entry point for customer/order/inventory microservices",
    version="1.0.0",
)

class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=255)

class StockIn(BaseModel):
    sku: str
    product_name: str
    quantity: int = Field(ge=0, le=1000000)

class CheckoutIn(BaseModel):
    customer_id: int = Field(gt=0)
    sku: str
    quantity: int = Field(gt=0, le=10000)

def request_json(method: str, url: str, **kwargs):
    try:
        with httpx.Client(timeout=TIMEOUT) as client:
            response = client.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail=exc.response.text)
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail=f"Downstream service unavailable: {url}")

@app.get("/")
def root():
    return {"status": "ok", "service": "api-gateway"}

@app.get("/health")
def health():
    # Gateway health is local; dependency health is exposed separately.
    return {"status": "ok", "service": "api-gateway"}

@app.post("/customers", status_code=201)
def create_customer(payload: CustomerIn):
    return request_json("POST", f"{CUSTOMER_SERVICE_URL}/customers", json=payload.model_dump())

@app.post("/inventory/stock", status_code=201)
def stock_item(payload: StockIn):
    return request_json("POST", f"{INVENTORY_SERVICE_URL}/inventory/stock", json=payload.model_dump())

@app.post("/checkout", status_code=201)
def checkout(payload: CheckoutIn):
    # Gateway -> Order Service -> Customer Service + Inventory Service -> MariaDB
    return request_json("POST", f"{ORDER_SERVICE_URL}/orders", json=payload.model_dump())

@app.get("/orders/{order_id}")
def get_order(order_id: int):
    return request_json("GET", f"{ORDER_SERVICE_URL}/orders/{order_id}")

@app.post("/demo/seed")
def seed_demo():
    # Convenience endpoint for generating a small, repeatable demo dataset.
    suffix = random.randint(100000, 999999)
    customer = request_json(
        "POST", f"{CUSTOMER_SERVICE_URL}/customers",
        json={"name": f"Demo Customer {suffix}", "email": f"demo{suffix}@example.test"},
    )
    stock = request_json(
        "POST", f"{INVENTORY_SERVICE_URL}/inventory/stock",
        json={"sku": "DEMO-001", "product_name": "Demo Product", "quantity": 100},
    )
    return {"customer": customer, "inventory": stock}
