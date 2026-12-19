from app.core.exceptions import Conflict, Forbidden, NotFound
from app.models import Item
from app.repositories.avis import AvisRepository
from app.repositories.item import ItemRepository


class ItemService:
    def __init__(self, db):
        self.db = db
        self.repository = ItemRepository(db)

    def get(self, item_id, *, lock=False):
        item = self.repository.get(item_id, lock=lock)
        if item is None:
            raise NotFound("Item not found.")
        return item

    def detail(self, item_id):
        item = self.get(item_id)
        average, count = AvisRepository(self.db).lender_rating(item.owner_id)
        return item, average, count

    def list(self, **filters):
        return self.repository.list(**filters)

    def mine(self, *, current_user_id, skip, limit):
        return self.repository.mine(current_user_id=current_user_id, skip=skip, limit=limit)

    def create(self, payload, *, current_user_id):
        return self.repository.add(Item(**payload.model_dump(), owner_id=current_user_id))

    def owned_item(self, item_id, current_user_id):
        # Serialize writes with ReservationService.create before checking history.
        item = self.get(item_id, lock=True)
        if item.owner_id != current_user_id:
            raise Forbidden("Only the owner can manage this item.")
        return item

    def update(self, item_id, payload, *, current_user_id, replace=False):
        item = self.owned_item(item_id, current_user_id)
        for name, value in payload.model_dump(exclude_unset=not replace).items():
            setattr(item, name, value)
        self.db.flush()
        return item

    def delete(self, item_id, *, current_user_id):
        item = self.owned_item(item_id, current_user_id)
        if self.repository.has_reservations(item.id):
            raise Conflict("This item has reservation history. Unlist it instead.")
        self.repository.delete(item)
