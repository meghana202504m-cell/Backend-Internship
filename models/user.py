
from sqlmodel import SQLModel, Field, Relationship


class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    email: str = Field(index=True, unique=True)
    hashed_password: str
    role: str = "user"

    items: list["Item"] = Relationship(back_populates="owner")
    tasks: list["Task"] = Relationship(back_populates="owner")
