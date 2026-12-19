from uuid import UUID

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

CURRENT = "my-current-password"
NEW = "a-different-password"
CHANGE = {"current_password": CURRENT, "new_password": NEW}
PASSWORD_URL = "/auth/me/password"


def login(client, email, password=CURRENT):
    return client.post("/auth/login", data={"username": email, "password": password})


def session_headers(client, email, password=CURRENT):
    response = login(client, email, password)
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.fixture
def account(client):
    response = client.post("/auth/register", json={
        "email": "account@example.org", "display_name": "Test account", "password": CURRENT,
    })
    assert response.status_code == 201
    return response.json()


def test_ac_03_1_change_revokes_only_own_sessions(client, account, client_bob, bob, db):
    email = account["email"]
    first, second = session_headers(client, email), session_headers(client, email)
    assert first != second
    for headers in (first, second):
        assert client.get("/auth/me", headers=headers).status_code == 200
    previous_hash = db.get(User, UUID(account["id"])).password_hash
    response = client.post(PASSWORD_URL, headers=first, json=CHANGE)
    assert response.status_code == 200
    db.expire_all()
    user = db.get(User, UUID(account["id"]))
    assert user.token_version == 1
    assert user.password_hash not in (previous_hash, NEW)
    for headers in (first, second):
        assert client.get("/auth/me", headers=headers).status_code == 401
        assert client.patch("/auth/me", headers=headers, json={"display_name": "Expired"}).status_code == 401
        assert client.post(PASSWORD_URL, headers=headers, json=CHANGE).status_code == 401
    assert login(client, email).status_code == 401
    assert client.get("/auth/me", headers=session_headers(client, email, NEW)).json() == account
    assert client_bob.get("/auth/me").json()["id"] == str(bob.id)


def test_ac_03_2_wrong_password_preserves_sessions(client, account):
    headers = session_headers(client, account["email"])
    response = client.post(PASSWORD_URL, headers=headers, json={**CHANGE, "current_password": "wrong"})
    assert response.status_code == 403
    assert client.get("/auth/me", headers=headers).json() == account
    assert login(client, account["email"]).status_code == 200


@pytest.mark.parametrize(("password", "status"), [(CURRENT, 409), ("x" * 11, 422), ("x" * 129, 422)])
def test_ac_03_3_reject_reused_or_invalid_password(client, account, password, status):
    headers = session_headers(client, account["email"])
    response = client.post(PASSWORD_URL, headers=headers, json={**CHANGE, "new_password": password})
    assert response.status_code == status
    assert client.get("/auth/me", headers=headers).json() == account
    assert login(client, account["email"]).status_code == 200


def test_ac_03_5_password_change_requires_login(client, account):
    for headers in ({}, {"Authorization": "Bearer invalid"}):
        assert client.post(PASSWORD_URL, headers=headers, json=CHANGE).status_code == 401
    assert login(client, account["email"]).status_code == 200


def test_ac_03_6_never_echo_passwords_or_hashes(client, account, db):
    headers = session_headers(client, account["email"])
    user = db.get(User, UUID(account["id"]))
    old_hash = user.password_hash
    for payload, status in [({**CHANGE, "new_password": "short-value"}, 422),
                            ({**CHANGE, "current_password": "wrong-value"}, 403),
                            ({**CHANGE, "new_password": CURRENT}, 409), (CHANGE, 200)]:
        response = client.post(PASSWORD_URL, headers=headers, json=payload)
        assert response.status_code == status
        db.refresh(user)
        for secret in [*payload.values(), old_hash, user.password_hash, "password_hash"]:
            assert secret not in response.text


def test_ac_01_4_password_change_rejects_forged_identity(client, account, bob):
    headers = session_headers(client, account["email"])
    response = client.post(PASSWORD_URL, headers=headers, json={**CHANGE, "user_id": str(bob.id)})
    assert response.status_code == 422
    assert client.get("/auth/me", headers=headers).json() == account
    assert login(client, account["email"]).status_code == 200


@pytest.mark.parametrize("length", [12, 128])
def test_ac_03_1_password_length_boundaries(client, account, length):
    password = "x" * length
    headers = session_headers(client, account["email"])
    response = client.post(PASSWORD_URL, headers=headers, json={**CHANGE, "new_password": password})
    assert response.status_code == 200
    assert login(client, account["email"], password).status_code == 200


def test_ac_02_3_max_length_after_trimming(client_alice):
    name = "ß" * 80
    response = client_alice.patch("/auth/me", json={"display_name": f" {name} "})
    assert response.status_code == 200
    assert response.json()["display_name"] == name
