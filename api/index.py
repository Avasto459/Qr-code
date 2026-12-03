import os

os.environ.setdefault("DASTARKHON_DATA", "/tmp/dastarkhon")
os.environ.setdefault(
    "DASTARKHON_DEMO_PASSWORDS",
    '{"admin":"_3l0yWFZ2Q","kitchen":"7xRkuM9EUA","waiter":"XvB1ir2BSA","cashier":"QfcXZi-GbQ"}',
)

from app.main import app


__all__ = ["app"]
