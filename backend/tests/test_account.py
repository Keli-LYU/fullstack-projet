import pytest
from app.models import User


def test_ac_02_1_view_own_account(client_alice, alice):
    response = client_alice.get("/auth/me")
    assert response.status_code == 200
    assert response.json() == {"id": str(alice.id), "email": alice.email, "display_name": "Alice"}


def test_ac_02_2_rename_preserves_ownership(client, client_alice, client_bob, item_velo, reservation_active, db):
    before = client_alice.get("/auth/me").json()
    loan = f"/reservations/{reservation_active['id']}"
    assert client_alice.post(f"{loan}/complete").status_code == 200
    assert client_bob.post(f"{loan}/avis", json={"note": 4}).status_code == 201

    response = client_alice.patch("/auth/me", json={"display_name": "  Álice Chen  "})
    assert response.status_code == 200
    assert response.json() == {**before, "display_name": "Álice Chen"}
    db.expire_all()
    assert client_alice.get("/auth/me").json() == response.json()
    path = f"/items/{item_velo['id']}"
    item = client.get(path).json()
    assert item["owner"] == {"id": before["id"], "display_name": "Álice Chen"}
    assert (item["rating_average"], item["review_count"]) == (4, 1)
    assert client_alice.get(loan).json()["borrower_id"] == reservation_active["borrower_id"]
    assert client_bob.patch(path, json={"titre": "Other"}).status_code == 403
    assert client_alice.patch(path, json={"titre": "Tent"}).status_code == 200
    # An old display name can be reused, without transferring ownership.
    assert client_bob.patch("/auth/me", json={"display_name": "Alice"}).status_code == 200
    assert client_bob.patch(path, json={"titre": "Other"}).status_code == 403


@pytest.mark.parametrize("name", ["Alice", "aLiCe", "É" * 80, "A"])
def test_ac_02_3_save_own_name_or_case_change(client_alice, name):
    result = client_alice.patch("/auth/me", json={"display_name": name})
    assert result.status_code == 200
    assert client_alice.get("/auth/me").json()["display_name"] == name


def test_ac_02_4_only_one_user_claims_name(client_bob, db, alice, bob):
    response = client_bob.patch("/auth/me", json={"display_name": " aLiCe "})
    assert response.status_code == 409
    assert response.json()["detail"] == "This display name is already taken."
    db.expire_all()
    assert (alice.display_name, bob.display_name) == ("Alice", "Bob")


@pytest.mark.parametrize("changes", [
    {"display_name": " "}, {"display_name": "a" * 81}, {"display_name": "a\0b"},
    {"display_name": None}, {"display_name": 123}, {"email": "changed@example.org"},
    {"display_name_key": "pretend"}, {},
])
def test_ac_02_5_reject_invalid_profile(client_alice, changes):
    before = client_alice.get("/auth/me").json()
    response = client_alice.patch("/auth/me", json={"display_name": "Changed", **changes} if changes else {})
    assert response.status_code == 422
    assert client_alice.get("/auth/me").json() == before


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer invalid"}])
def test_ac_02_6_profile_requires_login(client, headers, alice, db):
    assert client.get("/auth/me", headers=headers).status_code == 401
    result = client.patch("/auth/me", json={"display_name": "Changed"}, headers=headers)
    assert result.status_code == 401
    db.refresh(alice)
    assert alice.display_name == "Alice"


@pytest.mark.parametrize("field", ["id", "user_id", "token_version"])
def test_ac_01_4_profile_rejects_forged_identity(client_alice, alice, bob, field, db):
    response = client_alice.patch("/auth/me", json={"display_name": "New", field: str(bob.id)})
    assert response.status_code == 422
    db.expire_all()
    assert db.get(User, alice.id).display_name == "Alice"
    assert db.get(User, bob.id).display_name == "Bob"
