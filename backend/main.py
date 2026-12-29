"""Compatibility entry point: `python main.py` runs the Flask app."""
from __future__ import annotations

from wsgi import app

if __name__ == "__main__":
    import os

    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
        use_reloader=False,
    )
