import pytest

from fastapi.testclient import TestClient
from main import app, users_db, items, get_password_hash


client = TestClient(app)


# Reset test data before every test
@pytest.fixture(autouse=True)
def reset_database():

    users_db.clear()
    items.clear()

    # Create admin account for testing
    users_db["admin"] = {
        "username": "admin",
        "email": "admin@example.com",
        "hashed_password": get_password_hash("AdminPass123"),
        "role": "admin"
    }


# Helper function to register a normal user
def register_test_user(username="testuser"):

    return client.post(
        "/register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": "Password123"
        }
    )


# Helper function to get JWT token
def get_token(username, password):

    response = client.post(
        "/login",
        data={
            "username": username,
            "password": password
        }
    )

    return response.json()["access_token"]


# --------------------------------------------------
# TEST 1: REGISTER SUCCESS
# --------------------------------------------------

def test_register_success():

    response = register_test_user()

    assert response.status_code == 201
    assert response.json()["username"] == "testuser"


# --------------------------------------------------
# TEST 2: REGISTER FAILURE
# --------------------------------------------------

def test_register_failure():

    register_test_user()

    response = register_test_user()

    assert response.status_code == 409


# --------------------------------------------------
# TEST 3: LOGIN SUCCESS
# --------------------------------------------------

def test_login_success():

    register_test_user()

    response = client.post(
        "/login",
        data={
            "username": "testuser",
            "password": "Password123"
        }
    )

    assert response.status_code == 200
    assert "access_token" in response.json()


# --------------------------------------------------
# TEST 4: LOGIN FAILURE
# --------------------------------------------------

def test_login_failure():

    register_test_user()

    response = client.post(
        "/login",
        data={
            "username": "testuser",
            "password": "WrongPassword"
        }
    )

    assert response.status_code == 401


# --------------------------------------------------
# TEST 5: DELETE SUCCESS (ADMIN)
# --------------------------------------------------

def test_delete_success():

    token = get_token("admin", "AdminPass123")

    create_response = client.post(
        "/items",
        json={
            "name": "Laptop",
            "price": 50000
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    item_id = create_response.json()["id"]

    response = client.delete(
        f"/items/{item_id}",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Item deleted successfully"


# --------------------------------------------------
# TEST 6: DELETE FAILURE (NORMAL USER)
# --------------------------------------------------

def test_delete_failure():

    register_test_user("normaluser")

    token = get_token("normaluser", "Password123")

    create_response = client.post(
        "/items",
        json={
            "name": "Mouse",
            "price": 500
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    item_id = create_response.json()["id"]

    response = client.delete(
        f"/items/{item_id}",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 403
    assert response.json()["error"]["message"] == "Admin access required"