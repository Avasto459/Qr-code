import os
import sys
import traceback

os.environ.setdefault("DASTARKHON_DATA", "/tmp/dastarkhon")


def app(environ, start_response):
    try:
        from app.main import app as flask_app

        return flask_app(environ, start_response)
    except Exception:
        body = traceback.format_exc().encode("utf-8")
        start_response(
            "500 Internal Server Error",
            [
                ("Content-Type", "text/plain; charset=utf-8"),
                ("Content-Length", str(len(body))),
            ],
        )
        return [body]
