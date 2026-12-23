from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.instrumentation.pymysql import PyMySQLInstrumentor

# 1. สร้าง TracerProvider เพื่อให้ระบบสร้างเลข traceparent แนบไปใน SQL Comment
if not isinstance(trace.get_tracer_provider(), TracerProvider):
    trace.set_tracer_provider(TracerProvider())

# 2. เปิดใช้งาน SQLCommenter บน PyMySQL
PyMySQLInstrumentor().instrument(enable_commenter=True)

