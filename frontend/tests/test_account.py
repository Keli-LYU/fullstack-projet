import unittest
from unittest.mock import patch

from app.api_client import ApiError, api_client
from app.main import app
from fastapi.testclient import TestClient

ACCOUNT = {"id": "019ba200-1000-7100-8000-000000000003", "display_name": "Alice", "email": "a@example.org"}
PASSWORDS = {
    "current_password": "previous-password",
    "new_password": "next-password",
    "confirm_password": "next-password",
}


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, follow_redirects=False)
        self.addCleanup(self.client.close)
        self.client.cookies.set("access_token", "alice-token")
        self.me = self.enterContext(patch.object(api_client, "me", return_value=ACCOUNT))

    def test_ac_02_1_view_own_account(self):
        response = self.client.get("/account")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.me.assert_called_once_with(token="alice-token")
        for text in ('href="/account"', "Account &amp; Profile", 'value="a@example.org" readonly',
                     'name="display_name" value="Alice"', 'action="/account/profile"',
                     'action="/account/password"', "sign you out on all devices"):
            self.assertIn(text, response.text)
        self.assertNotIn(ACCOUNT["id"], response.text)
        self.assertNotIn('name="email"', response.text)
        self.assertEqual(response.text.count('type="password"'), 3)

    def test_ac_02_2_save_profile_only_forwards_name(self):
        with patch.object(api_client, "_request", return_value=ACCOUNT) as send:
            response = self.client.post("/account/profile", data={
                "display_name": "Élodie", "user_id": "other", "email": "changed@example.org",
            })
        send.assert_called_once_with("PATCH", "/auth/me", token="alice-token", json={"display_name": "Élodie"})
        self.assertEqual(response.status_code, 303)
        self.me.return_value = {**ACCOUNT, "display_name": "Élodie"}
        page = self.client.get(response.headers["location"])
        self.assertIn("Your profile has been updated.", page.text)
        self.assertIn('value="Élodie"', page.text)

    def test_ac_02_4_taken_or_invalid_name_shows_safe_form(self):
        for code, text in [(409, "already taken"), (422, "1 to 80 characters")]:
            with self.subTest(code=code), patch.object(api_client, "update_profile", side_effect=ApiError(code, [])):
                response = self.client.post("/account/profile", data={"display_name": "<script>"})
                self.assertEqual(response.status_code, code)
                self.assertIn(text, response.text)
                self.assertIn("&lt;script&gt;", response.text)
                self.assertNotIn("<script>", response.text)

    def test_ac_02_6_expired_or_absent_sessions_return_to_account_after_login(self):
        for cookie in (True, False):
            if not cookie:
                self.client.cookies.clear()
            for method, url in [("GET", "/account"), ("POST", "/account/profile"), ("POST", "/account/password")]:
                self.me.side_effect = ApiError(401, "Sign in")
                with self.subTest(url=url, cookie=cookie), patch.object(
                    api_client, "_request", side_effect=ApiError(401, "Sign in")
                ):
                    response = self.client.request(method, url)
                    self.assertEqual(response.status_code, 303)
                    self.assertEqual(response.headers["location"], "/connexion?suivant=%2Faccount")
                    self.assertIn("Max-Age=0", response.headers["set-cookie"])
                    self.assertNotIn(ACCOUNT["email"], response.text)
        self.assertNotIn('href="/account"', self.client.get("/connexion").text)

    def test_ac_03_1_change_password_clears_cookie_and_redirects(self):
        with patch.object(api_client, "_request", return_value={}) as send:
            response = self.client.post("/account/password", data={**PASSWORDS, "user_id": "other"})
        send.assert_called_once_with("POST", "/auth/me/password", token="alice-token", json={
            "current_password": PASSWORDS["current_password"], "new_password": PASSWORDS["new_password"],
        })
        self.assertEqual(response.status_code, 303)
        self.assertIn("Max-Age=0", response.headers["set-cookie"])
        self.assertIn("Password changed. Please sign in again.", self.client.get(response.headers["location"]).text)

    def test_ac_03_4_mismatch_stops_submission(self):
        with patch.object(api_client, "change_password") as change:
            response = self.client.post("/account/password", data={**PASSWORDS, "confirm_password": "mismatch"})
        change.assert_not_called()
        self.assertEqual(response.status_code, 422)
        self.assertIn("Passwords do not match.", response.text)
        for value in [*PASSWORDS.values(), "mismatch"]:
            self.assertNotIn(value, response.text)

    def test_ac_03_6_never_echo_passwords_or_hashes(self):
        cases = [(403, "Current password is incorrect."), (409, "different from your current password"),
                 (422, "12 to 128 characters")]
        for status, message in cases:
            with self.subTest(status=status), patch.object(
                api_client, "change_password", side_effect=ApiError(status, "secret-hash")
            ):
                response = self.client.post("/account/password", data=PASSWORDS)
                self.assertEqual(response.status_code, status)
                self.assertIn(message, response.text)
                self.assertNotIn("set-cookie", response.headers)
                for secret in [*PASSWORDS.values(), "secret-hash"]:
                    self.assertNotIn(secret, response.text)
