import logging

from fastapi import FastAPI

from app.api.routes import router


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI()
    app.include_router(router)
    return app


app = create_app()
