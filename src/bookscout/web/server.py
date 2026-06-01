"""Entry point for the BookScout web beta: `bookscout-web`."""

from __future__ import annotations

from bookscout.config import settings


def run() -> None:
    """Initialize the DB and start the uvicorn server."""
    import uvicorn

    from bookscout.store import init_db

    init_db()
    print(f"BookScout web beta → http://{settings.web_host}:{settings.web_port}")
    uvicorn.run(
        "bookscout.web.app:app",
        host=settings.web_host,
        port=settings.web_port,
        reload=False,
    )


if __name__ == "__main__":
    run()
