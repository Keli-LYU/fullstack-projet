from sqlalchemy import func, or_, select

from app.models import Avis, Item, Reservation, User


def loan_parties(role):
    if role == "owner":
        return Item.owner_id, Reservation.borrower_id
    return Reservation.borrower_id, Item.owner_id


def has_review():
    return select(Avis.id).where(Avis.reservation_id == Reservation.id).exists().label("has_review")


class ReservationRepository:
    def __init__(self, db):
        self.db = db

    def get(self, reservation_id, *, lock=False):
        statement = select(Reservation).where(Reservation.id == reservation_id)
        if lock:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def list(self, *, current_user_id, item_id=None, skip=0, limit=20):
        statement = select(Reservation.__table__, has_review()).join(Item).where(or_(
            Reservation.borrower_id == current_user_id, Item.owner_id == current_user_id,
        )).order_by(Reservation.id)
        if item_id is not None:
            statement = statement.where(Reservation.item_id == item_id)
        return self.db.execute(statement.offset(skip).limit(limit)).mappings().all()

    def history(self, *, current_user_id, role, statut, skip, limit):
        viewer, other = loan_parties(role)
        statement = (
            select(
                Reservation.id, Reservation.item_id, Item.titre, User.display_name.label("other_party"),
                Reservation.date_debut, Reservation.date_fin, Reservation.statut, has_review(),
            )
            .select_from(Reservation)
            .join(Item, Item.id == Reservation.item_id)
            .join(User, User.id == other)
            .where(viewer == current_user_id)
        )
        if statut is not None:
            statement = statement.where(Reservation.statut == statut)
        statement = statement.order_by(Reservation.id.desc()).offset(skip).limit(limit)
        return self.db.execute(statement).mappings().all()

    def stats(self, *, current_user_id, role):
        viewer, _ = loan_parties(role)
        statement = (
            select(
                func.count().filter(Reservation.statut == "active").label("active"),
                func.count().filter(Reservation.statut == "terminee").label("terminee"),
                func.count().filter(Reservation.statut == "annulee").label("annulee"),
            )
            .select_from(Reservation).join(Item)
            .where(viewer == current_user_id)
        )
        return self.db.execute(statement).mappings().one()

    def overlaps(self, item_id, start, end):
        # Intervalles [début, fin) : deux réservations jointives sont autorisées.
        return self.db.scalar(select(Reservation.id).where(
            Reservation.item_id == item_id, Reservation.statut == 'active',
            Reservation.date_debut < end, Reservation.date_fin > start,
        ).limit(1)) is not None

    def add(self, reservation):
        self.db.add(reservation)
        self.db.flush()
        return reservation
