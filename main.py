
import os
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import httpx
import jwt
from jwt.exceptions import InvalidTokenError
from dotenv import load_dotenv
from pwdlib import PasswordHash

from fastapi import (
    FastAPI,
    HTTPException,
    Depends,
    status,
    Request
)

from fastapi.security import (
    OAuth2PasswordBearer,
    OAuth2PasswordRequestForm
)

from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder

from pydantic import BaseModel, Field, EmailStr

from sqlmodel import SQLModel, Field as SQLField
from sqlmodel import Session, select

from database import engine, get_session, create_db_and_tables


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY is missing. Add it to your .env file."
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(name)s:%(message)s"
)

logger = logging.getLogger(__name__)

password_hash = PasswordHash.recommended()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


# --------------------------------------------------
# DATABASE STARTUP
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    logger.info("Database tables created successfully")
    yield


app = FastAPI(
    title="Backend Internship API",
    lifespan=lifespan
)


# --------------------------------------------------
# CUSTOM ERROR HANDLERS
# --------------------------------------------------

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


# --------------------------------------------------
# PYDANTIC REQUEST AND RESPONSE MODELS
# --------------------------------------------------

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    email: EmailStr
    password: str = Field(min_length=8, max_length=100)


class UserPublic(BaseModel):
    username: str
    email: EmailStr
    role: str


class ItemCreate(BaseModel):
    name: str = Field(min_length=2, max_length=50)
    price: float = Field(gt=0)


class ItemPublic(BaseModel):
    id: int
    name: str
    price: float
    owner_username: str


# --------------------------------------------------
# SQLMODEL DATABASE TABLE
# --------------------------------------------------

class Item(SQLModel, table=True):
    id: int | None = SQLField(
        default=None,
        primary_key=True
    )

    name: str = SQLField(
        min_length=2,
        max_length=50
    )

    price: float = SQLField(gt=0)

    owner_username: str


# --------------------------------------------------
# IN-MEMORY USER STORAGE
# --------------------------------------------------

# Items are stored in SQLite.
# User accounts are still stored in memory for this task.

users_db = {}


# --------------------------------------------------
# PASSWORD FUNCTIONS
# --------------------------------------------------

def get_password_hash(password: str) -> str:
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:
    return password_hash.verify(
        plain_password,
        hashed_password
    )


# --------------------------------------------------
# JWT TOKEN CREATION
# --------------------------------------------------

def create_access_token(username: str):

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": username,
        "exp": expire
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


# --------------------------------------------------
# DEVELOPMENT ADMIN ACCOUNT
# --------------------------------------------------

admin_password = get_password_hash("AdminPass123")

users_db["admin"] = {
    "username": "admin",
    "email": "admin@example.com",
    "hashed_password": admin_password,
    "role": "admin"
}


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

def get_current_user(
    token: str = Depends(oauth2_scheme)
):

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired credentials",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        username = payload.get("sub")

        if not username:
            raise credentials_exception

    except InvalidTokenError:
        raise credentials_exception

    user = users_db.get(username)

    if user is None:
        raise credentials_exception

    return user


# --------------------------------------------------
# ADMIN AUTHORIZATION
# --------------------------------------------------

def get_admin_user(
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return current_user


# --------------------------------------------------
# BASIC ROUTES
# --------------------------------------------------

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


# --------------------------------------------------
# EXTERNAL API
# --------------------------------------------------

@app.get("/external")
async def get_external_data():

    try:
        async with httpx.AsyncClient(
            timeout=10.0
        ) as client:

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


# --------------------------------------------------
# USER REGISTRATION
# --------------------------------------------------

@app.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED
)
def register(user: UserCreate):

    if user.username in users_db:
        raise HTTPException(
            status_code=409,
            detail="Username already registered"
        )

    for existing_user in users_db.values():

        if (
            existing_user["email"].lower()
            == user.email.lower()
        ):
            raise HTTPException(
                status_code=409,
                detail="Email already registered"
            )

    new_user = {
        "username": user.username,
        "email": user.email,
        "hashed_password": get_password_hash(user.password),
        "role": "user"
    }

    users_db[user.username] = new_user

    logger.info(
        "User registered: %s",
        user.username
    )

    return new_user


# --------------------------------------------------
# USER LOGIN
# --------------------------------------------------

@app.post("/login")
def login(
    form_data: OAuth2PasswordRequestForm = Depends()
):

    user = users_db.get(form_data.username)

    if not user or not verify_password(
        form_data.password,
        user["hashed_password"]
    ):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    access_token = create_access_token(
        user["username"]
    )

    logger.info(
        "User logged in: %s",
        user["username"]
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# --------------------------------------------------
# CURRENT USER
# --------------------------------------------------

@app.get(
    "/me",
    response_model=UserPublic
)
def read_current_user(
    current_user: dict = Depends(get_current_user)
):
    return current_user


# --------------------------------------------------
# GET ALL ITEMS - DATABASE
# --------------------------------------------------

@app.get(
    "/items",
    response_model=list[ItemPublic]
)
def get_items(
    session: Session = Depends(get_session)
):

    statement = select(Item)

    items = session.exec(statement).all()

    return items


# --------------------------------------------------
# GET ITEM BY ID - DATABASE
# --------------------------------------------------

@app.get(
    "/items/{item_id}",
    response_model=ItemPublic
)
def get_item(
    item_id: int,
    session: Session = Depends(get_session)
):

    item = session.get(Item, item_id)

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Item not found"
        )

    return item


# --------------------------------------------------
# CREATE ITEM - DATABASE
# --------------------------------------------------

@app.post(
    "/items",
    response_model=ItemPublic,
    status_code=status.HTTP_201_CREATED
)
def create_item(
    item: ItemCreate,
    session: Session = Depends(get_session),
    current_user: dict = Depends(get_current_user)
):

    db_item = Item(
        name=item.name,
        price=item.price,
        owner_username=current_user["username"]
    )

    session.add(db_item)

    session.commit()

    session.refresh(db_item)

    logger.info(
        "Item %s created by %s",
        db_item.id,
        current_user["username"]
    )

    return db_item


# --------------------------------------------------
# UPDATE ITEM - OWNER OR ADMIN
# --------------------------------------------------

@app.put(
    "/items/{item_id}",
    response_model=ItemPublic
)
def update_item(
    item_id: int,
    updated_item: ItemCreate,
    session: Session = Depends(get_session),
    current_user: dict = Depends(get_current_user)
):

    db_item = session.get(Item, item_id)

    if not db_item:
        raise HTTPException(
            status_code=404,
            detail="Item not found"
        )

    is_admin = current_user["role"] == "admin"

    is_owner = (
        db_item.owner_username
        == current_user["username"]
    )

    if not is_admin and not is_owner:
        raise HTTPException(
            status_code=403,
            detail="You can only edit your own items"
        )

    db_item.name = updated_item.name
    db_item.price = updated_item.price

    session.add(db_item)

    session.commit()

    session.refresh(db_item)

    logger.info(
        "Item %s updated by %s",
        item_id,
        current_user["username"]
    )

    return db_item


# --------------------------------------------------
# DELETE ITEM - OWNER OR ADMIN
# --------------------------------------------------

@app.delete("/items/{item_id}")
def delete_item(
    item_id: int,
    session: Session = Depends(get_session),
    current_user: dict = Depends(get_current_user)
):

    db_item = session.get(Item, item_id)

    if not db_item:
        raise HTTPException(
            status_code=404,
            detail="Item not found"
        )

    is_admin = current_user["role"] == "admin"

    is_owner = (
        db_item.owner_username
        == current_user["username"]
    )

    if not is_admin and not is_owner:
        raise HTTPException(
            status_code=403,
            detail="You can only delete your own items"
        )

    session.delete(db_item)

    session.commit()

    logger.info(
        "Item %s deleted by %s",
        item_id,
        current_user["username"]
    )

    return {
        "message": "Item deleted successfully"
    }
