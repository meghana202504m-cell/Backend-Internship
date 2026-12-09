
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from database import get_session
from models.user import User
from models.item import Item
from schemas import ItemCreate, ItemPublic
from security import get_current_user

router = APIRouter(prefix="/items", tags=["Items"])

logger = logging.getLogger(__name__)


@router.get("/", response_model=list[ItemPublic])
def get_items(
    session: Session = Depends(get_session)
):
    return session.exec(select(Item)).all()


@router.get("/{item_id}", response_model=ItemPublic)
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


@router.post(
    "/",
    response_model=ItemPublic,
    status_code=status.HTTP_201_CREATED
)
def create_item(
    item: ItemCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    db_item = Item(
        name=item.name,
        price=item.price,
        user_id=current_user.id
    )

    session.add(db_item)
    session.commit()
    session.refresh(db_item)

    logger.info(
        "Item %s created by %s",
        db_item.id,
        current_user.username
    )

    return db_item


@router.put("/{item_id}", response_model=ItemPublic)
def update_item(
    item_id: int,
    updated_item: ItemCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    db_item = session.get(Item, item_id)

    if not db_item:
        raise HTTPException(
            status_code=404,
            detail="Item not found"
        )

    is_admin = current_user.role == "admin"
    is_owner = db_item.user_id == current_user.id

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
        current_user.username
    )

    return db_item


@router.delete("/{item_id}")
def delete_item(
    item_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    db_item = session.get(Item, item_id)

    if not db_item:
        raise HTTPException(
            status_code=404,
            detail="Item not found"
        )

    is_admin = current_user.role == "admin"
    is_owner = db_item.user_id == current_user.id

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
        current_user.username
    )

    return {"message": "Item deleted successfully"}
