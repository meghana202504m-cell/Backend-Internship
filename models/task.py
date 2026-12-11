from typing import TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from models.user import User


class Task(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=500)
    completed: bool = False

    user_id: int = Field(foreign_key="user.id")

    owner: "User" = Relationship(back_populates="tasks")