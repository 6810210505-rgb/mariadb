# MariaDB Microservices Observability Lab

## Request flow
Client -> API Gateway (`app`, host port 8000) -> Order Service
Order Service -> Customer Service (validate customer)
Order Service -> Inventory Service (reserve stock)
Customer, Inventory, and Order services each access their own tables in MariaDB.

All Python services use:
- `opentelemetry-instrument` to auto-instrument FastAPI and HTTPX.
- `sitecustomize.py` to instrument PyMySQL with SQLCommenter enabled.
- `OTEL_PYTHON_DISABLED_INSTRUMENTATIONS=pymysql` to avoid the distro auto-instrumenting PyMySQL a second time.
- A unique `OTEL_SERVICE_NAME` and shared OTLP endpoint at Alloy.

`main.py` contains business/API code only; it has no OpenTelemetry imports or manual spans.

## First run
From this directory:
```bash
docker compose config
docker compose up -d --build
docker compose ps
```

Create a customer:
```bash
curl -sS -X POST http://localhost:8000/customers \
  -H 'Content-Type: application/json' \
  -d '{"name":"Alice Example","email":"alice@example.test"}'
```
Use the returned `id`, then seed stock:
```bash
curl -sS -X POST http://localhost:8000/inventory/stock \
  -H 'Content-Type: application/json' \
  -d '{"sku":"DEMO-001","product_name":"Demo Product","quantity":50}'
```
Create an order (replace customer_id):
```bash
curl -sS -X POST http://localhost:8000/checkout \
  -H 'Content-Type: application/json' \
  -d '{"customer_id":1,"sku":"DEMO-001","quantity":2}'
```
Or use `/demo/seed` to create one demo customer and add stock in one request.

## Trace expectation
A successful `/checkout` request should produce one trace with spans for:
- `api-gateway`
- `order-service`
- `customer-service`
- `inventory-service`
- MariaDB client spans from PyMySQL

## Important lab limitations
- This lab uses one MariaDB instance/database with separate service-owned tables. It demonstrates service boundaries and network calls, not fully isolated database-per-service production deployment.
- If an old MariaDB named volume already exists, init SQL files will not rerun automatically. Apply the schema manually or use a fresh volume only if you intentionally want to discard existing DB data.
- Inventory reservation and order insertion are not yet a distributed transaction. A production workflow should add compensation (Saga) or an outbox/event-driven design.
- The existing old monolith endpoints (`/seed`, `/workload`, `/db-stats`) are replaced by Gateway business endpoints in this first microservices cut. Do not expect those routes to remain.
