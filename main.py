
import logging
from contextlib import asynccontextmanager

import httpx

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder

from sqlmodel import Session, select

from database import engine, create_db_and_tables
from models.user import User
from models.item import Item
from routers import users, items
from security import get_password_hash


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(name)s:%(message)s"
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()

    # Create a development admin account if it doesn't exist
    with Session(engine) as session:
        admin = session.exec(
            select(User).where(User.username == "admin")
        ).first()

        if not admin:
            admin = User(
                username="admin",
                email="admin@example.com",
                hashed_password=get_password_hash("AdminPass123"),
                role="admin"
            )

            session.add(admin)
            session.commit()

    logger.info("Database tables created successfully")

    yield


app = FastAPI(
    title="Backend Internship API",
    lifespan=lifespan
)


# Custom HTTP error handler
@app.exception_handler(HTTPException)
async def custom_http_exception_handler(
    request: Request,
    exc: HTTPException
):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.status_code,
                "message": exc.detail
            }
        },
        headers=exc.headers
    )


# Custom validation error handler
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
):
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": 422,
                "message": "Input validation failed",
                "details": jsonable_encoder(exc.errors())
            }
        }
    )


# Basic endpoints
@app.get("/")
def home():
    return {
        "message": "Welcome to Backend Internship API"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


# External API
@app.get("/external")
async def get_external_data():
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                "https://jsonplaceholder.typicode.com/posts/1"
            )

            response.raise_for_status()

            return response.json()

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="External API request timed out"
        )

    except httpx.HTTPStatusError:
        raise HTTPException(
            status_code=502,
            detail="External API returned an error"
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Could not connect to external API"
        )


# Connect routers
app.include_router(users.router)
app.include_router(items.router)
