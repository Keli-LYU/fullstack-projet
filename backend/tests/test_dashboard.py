from datetime import date

import pytest

from app.models import Item, Reservation

MINE = "/items/mine"
STATS = "/reservations/stats"


def test_ac_04_1_my_listings(db, alice, bob, client_alice, reservation_active):
    db.add_all([
        Item(owner_id=alice.id, titre="Tent", tarif_jour=9, disponible=False),
        Item(owner_id=bob.id, titre="Other person's camera", tarif_jour=20),
        Item(owner_id=alice.id, titre="Tripod", tarif_jour=5),
    ])
    db.flush()
    for index, (title, available, history) in enumerate([
        ("Tripod", True, False), ("Tent", False, False), ("Vélo de ville", True, True),
    ]):
        page = client_alice.get(MINE, params={"skip": index, "limit": 1})
        assert page.status_code == 200
        data = page.json()
        assert (data["total"], data["available"]) == (3, 2)
        item, = data["items"]
        assert (item["titre"], item["disponible"], item["has_reservations"]) == (title, available, history)
    assert client_alice.get(MINE, params={"skip": 3}).json() == {"total": 3, "available": 2, "items": []}


def test_ac_04_2_exclude_other_items(client, client_bob, item_velo):
    assert client.get(MINE).status_code == 401
    assert client_bob.get(MINE).json() == {"total": 0, "available": 0, "items": []}
    for query in [{"owner_id": item_velo["owner_id"]}, {"skip": -1}, {"limit": 101}]:
        assert client_bob.get(MINE, params=query).status_code == 422


def test_ac_05_1_edit_listing(client_alice, item_velo):
    path = f"/items/{item_velo['id']}"
    assert client_alice.patch(path, json={"disponible": False}).status_code == 200
    changes = {"titre": "Mountain bike", "description": None, "tarif_jour": 25.99}
    assert client_alice.patch(path, json=changes).status_code == 200
    saved = client_alice.get(path).json()
    assert all(saved[key] == value for key, value in changes.items())
    assert saved["disponible"] is False


@pytest.mark.parametrize("changes", [{"titre": "Not mine"}, {"disponible": False}, {"disponible": True}])
def test_ac_05_2_edit_forbidden(client_bob, item_velo, changes):
    path = f"/items/{item_velo['id']}"
    before = client_bob.get(path).json()
    assert client_bob.patch(path, json=changes).status_code == 403
    assert client_bob.get(path).json() == before


def test_ac_05_3_unlist_blocks_booking(client_alice, client_bob, reservation_active):
    item_id = reservation_active["item_id"]
    path = f"/items/{item_id}"
    assert client_alice.patch(path, json={"disponible": False}).status_code == 200
    assert client_bob.get("/items?disponible=true").json() == []
    assert client_bob.get(path).json()["disponible"] is False
    assert client_bob.post("/reservations", json={
        "item_id": item_id, "date_debut": "2026-10-01", "date_fin": "2026-10-03",
    }).status_code == 409
    assert client_bob.get("/reservations/history").json()[0]["statut"] == "active"
    assert client_alice.post(f"/reservations/{reservation_active['id']}/complete").status_code == 200


def test_ac_05_4_relist_item(client_alice, client_bob, item_velo):
    path = f"/items/{item_velo['id']}"
    for available in (False, True):
        assert client_alice.patch(path, json={"disponible": available}).status_code == 200
    assert client_bob.get("/items?disponible=true").json() == [item_velo]
    assert client_bob.post("/reservations", json={
        "item_id": item_velo["id"], "date_debut": "2026-10-01", "date_fin": "2026-10-03",
    }).status_code == 201


def test_ac_05_5_invalid_edit(client_alice, item_velo):
    path = f"/items/{item_velo['id']}"
    before = client_alice.get(path).json()
    assert client_alice.patch(path, json={"titre": "X", "tarif_jour": -1}).status_code == 422
    assert client_alice.get(path).json() == before


def test_ac_07_1_completed_count(db, alice, bob, charlie, client_alice, client_bob, client_charlie, item_velo):
    other = Item(owner_id=bob.id, titre="Camera", tarif_jour=2)
    db.add(other)
    db.flush()

    def add(item_id, borrower, status):
        db.add(Reservation(item_id=item_id, borrower_id=borrower.id, statut=status,
                           date_debut=date(2026, 1, 1), date_fin=date(2026, 1, 2)))

    for status in ["terminee"] * 22 + ["annulee", "active"]:
        add(item_velo["id"], bob, status)
    add(other.id, alice, "terminee")
    add(other.id, charlie, "annulee")
    db.flush()
    owner = {"role": "owner"}
    assert len(client_alice.get("/reservations/history", params=owner).json()) == 20
    expected = {"active": 1, "terminee": 22, "annulee": 1}
    assert client_alice.get(STATS, params=owner).json() == expected
    assert client_bob.get(STATS).json() == expected
    assert client_alice.get(STATS).json() == {"active": 0, "terminee": 1, "annulee": 0}
    assert client_charlie.get(STATS, params=owner).json() == {"active": 0, "terminee": 0, "annulee": 0}


def test_ac_07_2_private_stats(client, client_bob, alice, reservation_active):
    assert client.get(STATS).status_code == 401
    for query in [{"role": "admin"}, {"owner_id": str(alice.id)}, {"borrower_id": str(alice.id)}]:
        assert client_bob.get(STATS, params=query).status_code == 422
    assert client_bob.get(STATS, params={"role": "owner"}).json()["active"] == 0
