from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app.models import Item, Reservation


class ItemRepository:
    def __init__(self, db):
        self.db = db

    def get(self, item_id, *, lock=False):
        statement = select(Item).where(Item.id == item_id)
        if lock:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def list(self, skip=0, limit=20, q=None, disponible=None):
        statement = select(Item).options(joinedload(Item.owner)).order_by(Item.id)
        if q is not None:
            statement = statement.where(Item.titre.icontains(q, autoescape=True))
        if disponible is not None:
            statement = statement.where(Item.disponible == disponible)
        return list(self.db.scalars(statement.offset(skip).limit(limit)))

    def mine(self, *, current_user_id, skip, limit):
        owned = Item.owner_id == current_user_id
        total, available = self.db.execute(
            select(func.count(Item.id), func.count(Item.id).filter(Item.disponible)).where(owned)
        ).one()
        statement = (
            select(Item.id, Item.titre, Item.tarif_jour, Item.disponible,
                   Item.reservations.any().label("has_reservations"))
            .where(owned).order_by(Item.id.desc()).offset(skip).limit(limit)
        )
        return {"total": total, "available": available, "items": self.db.execute(statement).mappings().all()}

    def add(self, item):
        self.db.add(item)
        self.db.flush()
        return item

    def has_reservations(self, item_id):
        return self.db.scalar(select(select(Reservation.id).where(Reservation.item_id == item_id).exists()))

    def delete(self, item):
        self.db.delete(item)
        self.db.flush()
