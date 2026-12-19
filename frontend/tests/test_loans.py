import unittest
from unittest.mock import call, patch

from fastapi.testclient import TestClient

from app.api_client import ApiError, api_client
from app.main import app


class MyLoansTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, follow_redirects=False)
        self.addCleanup(self.client.close)
        self.client.cookies.set("access_token", "viewer-token")
        self.loan = {
            "id": 21, "item_id": 8, "titre": "Camera", "other_party": "Alice & Bob",
            "statut": "active", "date_debut": "2026-12-01", "date_fin": "2026-12-02", "has_review": False,
        }
        self.stats = {"active": 14, "terminee": 22, "annulee": 5}
        self.send = self.enterContext(patch.object(api_client, "_request"))

    def test_ac_01_1_borrower_history(self):
        self.send.side_effect = [self.stats, [self.loan]]
        response = self.client.get("/my-loans")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        for text in ("My Loans", "As Borrower", "As Owner", "Alice &amp; Bob", "Camera", "2026-12-01",
                     "2026-12-02", "Cancel reservation", "/items/8#loan-21", "<dd>22</dd>"):
            self.assertIn(text, response.text)
        self.assertNotIn("Complete loan", response.text)
        self.assertEqual(self.send.call_args_list, [
            call("GET", "/reservations/stats", token="viewer-token", params={"role": "borrower"}),
            call("GET", "/reservations/history", token="viewer-token",
                 params={"role": "borrower", "skip": 0, "limit": 10}),
        ])

    def test_ac_01_1_review_only_completed_loans(self):
        for status, reviewed, label in [
            ("terminee", False, "Leave a review"), ("terminee", True, "Review submitted"),
            ("annulee", False, "View details"),
        ]:
            with self.subTest(status=status, reviewed=reviewed):
                self.send.side_effect = [self.stats, [dict(self.loan, statut=status, has_review=reviewed)]]
                page = self.client.get("/my-loans").text
                self.assertIn(label, page)
                self.assertEqual("Leave a review" in page, label == "Leave a review")
                self.assertNotIn("Cancel reservation", page)
                self.assertNotIn("Complete loan", page)

    def test_ac_01_2_login_redirect(self):
        self.send.side_effect = ApiError(401, "expired")
        for method, path in [("GET", "/my-loans"), ("POST", "/my-loans/21/cancel")]:
            response = self.client.request(method, path)
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.headers["location"], "/connexion?suivant=%2Fmy-loans")
            self.assertIn("Max-Age=0", response.headers["set-cookie"])

    def test_ac_02_1_owner_history(self):
        self.send.side_effect = [self.stats, [self.loan, dict(self.loan, id=22, statut="terminee")]]
        page = self.client.get("/my-loans?role=owner").text
        for text in ("Lending history", "Complete loan", "Cancel reservation", "<th>Borrower</th>",
                     'action="/my-loans/21/complete?role=owner&amp;statut=all&amp;page=1"'):
            self.assertIn(text, page)
        self.assertNotIn("Leave a review", page)
        self.assertNotIn("/my-loans/22/complete", page)
        for request in self.send.call_args_list:
            self.assertEqual(request.kwargs["params"]["role"], "owner")

    def test_ac_02_2_complete_forbidden(self):
        self.send.side_effect = ApiError(403, "private detail")
        response = self.client.post("/my-loans/21/complete?role=owner")
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("private detail", response.text)

    def test_ac_02_3_owner_complete(self):
        response = self.client.post("/my-loans/21/complete?role=owner&statut=active&page=2")
        self.send.assert_called_once_with("POST", "/reservations/21/complete", token="viewer-token")
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/my-loans?role=owner&statut=active&page=2&result=completed")
        self.send.side_effect = [dict(self.stats, active=10)]
        adjusted = self.client.get(response.headers["location"])
        self.assertEqual(adjusted.headers["location"], "/my-loans?role=owner&statut=active&page=1&result=completed")

    def test_ac_02_4_cancel_once(self):
        for error, result, message in [
            (None, "cancelled", "Reservation cancelled."),
            (ApiError(409, "conflit"), "conflict", "already been completed or cancelled"),
        ]:
            self.send.side_effect = [error, self.stats, []]
            response = self.client.post("/my-loans/21/cancel", data={"statut": "terminee", "user_id": "other"})
            self.send.assert_called_with("PATCH", "/reservations/21", token="viewer-token", json={"statut": "annulee"})
            self.assertEqual(response.status_code, 303)
            self.assertIn("result=" + result, response.headers["location"])
            self.assertIn(message, self.client.get(response.headers["location"]).text)

    def test_ac_03_1_status_pagination(self):
        self.send.side_effect = [self.stats, [dict(self.loan, statut="terminee")]]
        page = self.client.get("/my-loans?role=owner&statut=terminee&page=2").text
        self.send.assert_called_with("GET", "/reservations/history", token="viewer-token",
                                     params={"role": "owner", "statut": "terminee", "skip": 10, "limit": 10})
        for number in (1, 3):
            self.assertIn(f'href="/my-loans?role=owner&amp;statut=terminee&amp;page={number}"', page)
        self.assertIn('value="terminee" selected', page)
        self.assertIn("Page 2 of 3", page)
        self.send.side_effect = [dict(self.stats, active=0), []]
        page = self.client.get("/my-loans?role=owner&statut=active").text
        self.assertIn("No active loans.", page)
        self.assertIn("Show all statuses", page)

    def test_ac_03_2_invalid_filter_422(self):
        for query in ["page=0", "role=admin", "statut=bad"]:
            self.assertEqual(self.client.get("/my-loans?" + query).status_code, 422)
        self.send.assert_not_called()
