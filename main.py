
import os
from datetime import datetime, timedelta, timezone

import httpx
import jwt
from jwt.exceptions import InvalidTokenError
from dotenv import load_dotenv
from pwdlib import PasswordHash

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

app = FastAPI(title="Backend Internship API")

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing from .env file")

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

password_hash = PasswordHash.recommended()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


# --------------------------------------------------
# PYDANTIC MODELS
# --------------------------------------------------

class ItemCreate(BaseModel):
    name: str
    price: float


class Item(BaseModel):
    id: int
    name: str
    price: float
    owner_username: str


class UserCreate(BaseModel):
    username: str
    email: str
    password: str


class UserPublic(BaseModel):
    username: str
    email: str
    role: str


# --------------------------------------------------
# IN-MEMORY DATABASE
# --------------------------------------------------

items = []
users_db = {}


# --------------------------------------------------
# DAY 1: BASIC FASTAPI ENDPOINTS
# --------------------------------------------------

@app.get("/health")
def health_check():
    return {"status": "healthy"}


# --------------------------------------------------
# DAY 2: CRUD OPERATIONS
# --------------------------------------------------

@app.get("/items", response_model=list[Item])
def get_items():
    return items


@app.get("/items/{item_id}", response_model=Item)
def get_item(item_id: int):

    for item in items:
        if item.id == item_id:
            return item

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Item not found"
    )


# --------------------------------------------------
# DAY 3: EXTERNAL API INTEGRATION USING HTTPX
# --------------------------------------------------

@app.get("/external")
async def get_external_data():

    url = "https://jsonplaceholder.typicode.com/posts/1"

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()

        return {
            "id": data["id"],
            "title": data["title"],
            "body": data["body"]
        }

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="External API request timed out"
        )

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"External API returned status {exc.response.status_code}"
        )

    except (httpx.RequestError, ValueError, KeyError):
        raise HTTPException(
            status_code=503,
            detail="External API is unavailable or returned invalid data"
        )


# --------------------------------------------------
# DAY 4: PASSWORD HASHING AND AUTHENTICATION
# --------------------------------------------------

def get_password_hash(password: str):
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str):
    return password_hash.verify(plain_password, hashed_password)


def create_access_token(username: str):

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": username,
        "exp": expire
    }

    token = jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return token


def get_current_user(token: str = Depends(oauth2_scheme)):

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        username = payload.get("sub")

        if username is None:
            raise credentials_exception

    except InvalidTokenError:
        raise credentials_exception

    user = users_db.get(username)

    if user is None:
        raise credentials_exception

    return user


# --------------------------------------------------
# DAY 5: CREATE ADMIN ACCOUNT FOR TESTING
# --------------------------------------------------

# Temporary development-only admin account.
# Do not hardcode admin credentials in production.

admin_password = get_password_hash("AdminPass123")

users_db["admin"] = {
    "username": "admin",
    "email": "admin@example.com",
    "hashed_password": admin_password,
    "role": "admin"
}


# --------------------------------------------------
# DAY 5: AUTHORIZATION DEPENDENCY
# --------------------------------------------------

def get_admin_user(
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )

    return current_user


# --------------------------------------------------
# DAY 4: USER REGISTRATION
# --------------------------------------------------

@app.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(user: UserCreate):

    if user.username in users_db:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists"
        )

    hashed_password = get_password_hash(user.password)

    users_db[user.username] = {
        "username": user.username,
        "email": user.email,
        "hashed_password": hashed_password,
        "role": "user"
    }

    return {
        "message": "User registered successfully",
        "username": user.username
    }


# --------------------------------------------------
# DAY 4: USER LOGIN
# --------------------------------------------------

@app.post("/login")
def login_user(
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

    access_token = create_access_token(user["username"])

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# --------------------------------------------------
# DAY 4: GET CURRENT LOGGED-IN USER
# --------------------------------------------------

@app.get("/me", response_model=UserPublic)
def read_current_user(
    current_user: dict = Depends(get_current_user)
):

    return current_user


# --------------------------------------------------
# DAY 5: CREATE ITEM WITH OWNER INFORMATION
# --------------------------------------------------

@app.post(
    "/items",
    response_model=Item,
    status_code=status.HTTP_201_CREATED
)
def create_item(
    item: ItemCreate,
    current_user: dict = Depends(get_current_user)
):

    new_item = Item(
        id=max((existing.id for existing in items), default=0) + 1,
        name=item.name,
        price=item.price,
        owner_username=current_user["username"]
    )

    items.append(new_item)

    return new_item


# --------------------------------------------------
# DAY 5: UPDATE ONLY OWN ITEMS
# --------------------------------------------------

@app.put("/items/{item_id}", response_model=Item)
def update_item(
    item_id: int,
    updated_item: ItemCreate,
    current_user: dict = Depends(get_current_user)
):

    for index, existing_item in enumerate(items):

        if existing_item.id == item_id:

            if existing_item.owner_username != current_user["username"]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You can only edit your own items"
                )

            updated_item_data = Item(
                id=item_id,
                name=updated_item.name,
                price=updated_item.price,
                owner_username=existing_item.owner_username
            )

            items[index] = updated_item_data

            return updated_item_data

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Item not found"
    )


# --------------------------------------------------
# DAY 5: DELETE ITEMS - ADMIN ONLY
# --------------------------------------------------

@app.delete("/items/{item_id}")
def delete_item(
    item_id: int,
    current_user: dict = Depends(get_admin_user)
):

    for index, item in enumerate(items):

        if item.id == item_id:

            items.pop(index)

            return {
                "message": "Item deleted successfully"
            }

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Item not found"
    )
