import os

os.environ.setdefault("DASTARKHON_DATA", "/tmp/dastarkhon")

from app.main import app


__all__ = ["app"]
