
from sqlmodel import SQLModel, Field, Relationship


class Item(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(min_length=2, max_length=50)
    price: float = Field(gt=0)

    user_id: int = Field(foreign_key="user.id")

    owner: "User" = Relationship(back_populates="items")
