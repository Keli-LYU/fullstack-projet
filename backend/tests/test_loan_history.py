import pytest

HISTORY = "/reservations/history"


def book(owner, borrower, title):
    item = owner.post("/items", json={"titre": title, "tarif_jour": 10})
    assert item.status_code == 201
    response = borrower.post("/reservations", json={
        "item_id": item.json()["id"], "date_debut": "2026-09-07", "date_fin": "2026-09-09",
    })
    assert response.status_code == 201
    return response.json()["id"]


@pytest.fixture
def mixed_loans(client_alice, client_bob, client_charlie, reservation_active):
    # Bob borrowed from Alice and lent to Charlie. Charlie also borrowed from Alice.
    lent = book(client_bob, client_charlie, "Camera")
    book(client_alice, client_charlie, "Tent")
    return reservation_active, lent


def test_ac_01_1_borrower_history(client_bob, mixed_loans, item_velo):
    loan, _ = mixed_loans
    response = client_bob.get(HISTORY)
    assert response.status_code == 200
    assert response.json() == [{
        "id": loan["id"], "item_id": item_velo["id"], "titre": item_velo["titre"],
        "other_party": "Alice", "date_debut": "2026-09-01", "date_fin": "2026-09-05",
        "statut": "active", "has_review": False,
    }]


def test_ac_01_2_anonymous_401(client):
    assert client.get(HISTORY).status_code == 401


def test_ac_02_1_owner_history(client_bob, mixed_loans):
    _, lent = mixed_loans
    response = client_bob.get(HISTORY, params={"role": "owner"})
    assert response.status_code == 200
    assert [(r["id"], r["titre"], r["other_party"]) for r in response.json()] == [(lent, "Camera", "Charlie")]


def test_ac_02_2_complete_forbidden(client_bob, client_charlie, reservation_active):
    for actor in (client_bob, client_charlie):
        assert actor.post(f"/reservations/{reservation_active['id']}/complete").status_code == 403
    assert client_bob.get(HISTORY).json()[0]["statut"] == "active"


def test_ac_02_3_owner_complete(client_alice, client_bob, reservation_active):
    path = f"/reservations/{reservation_active['id']}"
    assert client_alice.post(f"{path}/complete").status_code == 200
    assert client_alice.post(f"{path}/complete").status_code == 409
    assert client_bob.get(HISTORY).json()[0]["has_review"] is False
    assert client_bob.post(f"{path}/avis", json={"note": 5}).status_code == 201
    for client, role in [(client_alice, "owner"), (client_bob, "borrower")]:
        entry = client.get(HISTORY, params={"role": role}).json()[0]
        assert entry["statut"] == "terminee"
        assert entry["has_review"] is True


@pytest.mark.parametrize("as_owner", [True, False])
def test_ac_02_4_cancel_once(client_alice, client_bob, reservation_active, as_owner):
    actor = client_alice if as_owner else client_bob
    path = f"/reservations/{reservation_active['id']}"
    assert actor.patch(path, json={"statut": "annulee"}).status_code == 200
    assert actor.patch(path, json={"statut": "annulee"}).status_code == 409
    for client, role in [(client_alice, "owner"), (client_bob, "borrower")]:
        assert client.get(HISTORY, params={"role": role}).json()[0]["statut"] == "annulee"


def test_ac_03_1_status_pagination(client_alice, client_bob, client_charlie, mixed_loans):
    first = mixed_loans[0]["id"]
    second = book(client_alice, client_bob, "Camera")
    third = book(client_alice, client_bob, "Projector")
    fourth = book(client_alice, client_bob, "Flash")
    assert client_alice.post(f"/reservations/{second}/complete").status_code == 200
    assert client_bob.patch(f"/reservations/{fourth}", json={"statut": "annulee"}).status_code == 200
    for params, ids in [
        ({}, [fourth, third, second, first]),
        ({"statut": "active", "limit": 1}, [third]),
        ({"statut": "active", "limit": 1, "skip": 1}, [first]),
        ({"statut": "active", "skip": 2}, []),
        ({"statut": "terminee"}, [second]),
        ({"statut": "annulee"}, [fourth]),
    ]:
        response = client_bob.get(HISTORY, params=params)
        assert response.status_code == 200
        assert [r["id"] for r in response.json()] == ids
    assert client_charlie.get(HISTORY, params={"role": "owner"}).json() == []


@pytest.mark.parametrize("query", [
    {"role": "admin"}, {"statut": "done"}, {"skip": -1}, {"limit": 0}, {"limit": 101}, {"borrower_id": "other"},
])
def test_ac_03_2_invalid_filter_422(client_bob, query):
    assert client_bob.get(HISTORY, params=query).status_code == 422
