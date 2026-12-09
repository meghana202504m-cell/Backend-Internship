
import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy.pool import StaticPool

from main import app
from database import get_session
from models import User, Item


# Create a separate in-memory database for testing
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def override_get_session():
    with Session(test_engine) as session:
        yield session


@pytest.fixture
def client():
    SQLModel.metadata.create_all(test_engine)

    app.dependency_overrides[get_session] = override_get_session

    test_client = TestClient(app)
    yield test_client
    test_client.close()

    app.dependency_overrides.clear()
    SQLModel.metadata.drop_all(test_engine)


@pytest.fixture
def auth_headers(client):
    # Register a test user
    register_response = client.post(
        "/register",
        json={
            "username": "testuser",
            "email": "testuser@example.com",
            "password": "TestPass123"
        }
    )
    assert register_response.status_code == 201

    # Login and obtain an access token
    login_response = client.post(
        "/login",
        data={
            "username": "testuser",
            "password": "TestPass123"
        }
    )
    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


# Test 1: Create an item
def test_create_item(client, auth_headers):
    response = client.post(
        "/items/",
        json={
            "name": "Test Laptop",
            "price": 50000
        },
        headers=auth_headers
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Test Laptop"
    assert response.json()["price"] == 50000


# Test 2: Get an existing item
def test_get_item(client, auth_headers):
    create_response = client.post(
        "/items/",
        json={"name": "Test Phone", "price": 20000},
        headers=auth_headers
    )

    item_id = create_response.json()["id"]

    response = client.get(f"/items/{item_id}")

    assert response.status_code == 200
    assert response.json()["name"] == "Test Phone"


# Test 3: Get a missing item
def test_get_missing_item(client):
    response = client.get("/items/999999")

    assert response.status_code == 404


# Test 4: Protected endpoint without token
def test_me_without_token(client):
    response = client.get("/me")

    assert response.status_code == 401


# Test 5: Protected endpoint with valid token
def test_me_with_token(client, auth_headers):
    response = client.get("/me", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["username"] == "testuser"
