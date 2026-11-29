
from fastapi import FastAPI, HTTPException

# Create FastAPI application
app = FastAPI()

# Sample data stored in a Python list
items = [
    {"id": 1, "name": "Laptop", "price": 50000},
    {"id": 2, "name": "Mobile", "price": 20000},
    {"id": 3, "name": "Keyboard", "price": 1500}
]


# Endpoint 1: Health check
@app.get("/health")
def health_check():
    return {"status": "healthy"}


# Endpoint 2: Get all items
@app.get("/items")
def get_items():
    return items


# Endpoint 3: Get item by ID
@app.get("/items/{item_id}")
def get_item(item_id: int):

    for item in items:
        if item["id"] == item_id:
            return item

    raise HTTPException(
        status_code=404,
        detail="Item not found"
    )
