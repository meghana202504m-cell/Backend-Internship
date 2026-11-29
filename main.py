
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel

app = FastAPI()


# Model for incoming request data
class ItemCreate(BaseModel):
    name: str
    price: float


# Model for API response data
class Item(BaseModel):
    id: int
    name: str
    price: float


# In-memory list
items = [
    {"id": 1, "name": "Laptop", "price": 50000},
    {"id": 2, "name": "Mobile", "price": 20000},
    {"id": 3, "name": "Keyboard", "price": 1500}
]


# 1. Health check
@app.get("/health")
def health_check():
    return {"status": "healthy"}


# 2. Get all items
@app.get("/items", response_model=list[Item])
def get_items():
    return items


# 3. Get item by ID
@app.get("/items/{item_id}", response_model=Item)
def get_item(item_id: int):

    for item in items:
        if item["id"] == item_id:
            return item

    raise HTTPException(
        status_code=404,
        detail="Item not found"
    )


# 4. Create a new item
@app.post(
    "/items",
    status_code=status.HTTP_201_CREATED,
    response_model=Item
)
def create_item(item: ItemCreate):

    new_id = max(
        (existing["id"] for existing in items),
        default=0
    ) + 1

    new_item = {
        "id": new_id,
        "name": item.name,
        "price": item.price
    }

    items.append(new_item)

    return new_item


# 5. Update an existing item
@app.put("/items/{item_id}", response_model=Item)
def update_item(item_id: int, updated_item: ItemCreate):

    for item in items:
        if item["id"] == item_id:

            item["name"] = updated_item.name
            item["price"] = updated_item.price

            return item

    raise HTTPException(
        status_code=404,
        detail="Item not found"
    )


# 6. Delete an item
@app.delete("/items/{item_id}")
def delete_item(item_id: int):

    for item in items:
        if item["id"] == item_id:

            items.remove(item)

            return {
                "message": "Item deleted successfully"
            }

    raise HTTPException(
        status_code=404,
        detail="Item not found"
    )
