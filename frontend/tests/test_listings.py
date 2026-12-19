import unittest
from unittest.mock import call, patch

from app.api_client import ApiError, api_client
from app.main import app
from fastapi.testclient import TestClient


class ListingsTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, follow_redirects=False)
        self.addCleanup(self.client.close)
        self.client.cookies.set("access_token", "owner-token")
        self.item = {
            "id": 7, "owner_id": "owner", "titre": "Tripod", "description": "Three legs",
            "tarif_jour": 8.5, "disponible": False, "has_reservations": False,
        }
        self.listings = {"total": 11, "available": 4, "items": [
            self.item, dict(self.item, id=8, titre="Camera", disponible=True, has_reservations=True),
        ]}
        self.stats = {"active": 1, "terminee": 23, "annulee": 4}
        self.send = self.enterContext(patch.object(api_client, "_request"))
        self.path = "/my-listings/7"

    def test_ac_01_2_login_required(self):
        self.send.side_effect = ApiError(401, "expired")
        for path in ("/my-listings", self.path + "/edit", self.path + "/delete"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 303)
            self.assertTrue(response.headers["location"].startswith("/connexion?suivant="))
        response = self.client.post(self.path + "/availability", data={"disponible": "true"})
        self.assertEqual(response.headers["location"], "/connexion?suivant=%2Fmy-listings")

    def test_ac_04_1_my_listings(self):
        self.send.side_effect = [self.listings, self.stats]
        response = self.client.get("/my-listings")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        for text in ("My Listings", "Tripod", "Camera", "Unlisted", "Available", "€8.50",
                     "<dd>11</dd>", "<dd>4</dd>", "<dd>23</dd>", "Relist", "Unlist",
                     "/my-listings/7/edit?page=1", "/my-listings/7/delete?page=1", "/my-listings?page=2"):
            self.assertIn(text, response.text)
        self.assertNotIn("/my-listings/8/delete", response.text)
        self.assertEqual(self.send.call_args_list, [
            call("GET", "/items/mine", token="owner-token", params={"skip": 0, "limit": 10}),
            call("GET", "/reservations/stats", token="owner-token", params={"role": "owner"}),
        ])
        self.send.side_effect = [self.listings, self.stats]
        page = self.client.get("/my-listings?page=2")
        self.assertIn("/my-listings?page=1", page.text)
        self.assertEqual(self.send.call_args_list[-2].kwargs["params"]["skip"], 10)

    def test_ac_04_2_no_foreign_listings(self):
        self.send.side_effect = [{"total": 0, "available": 0, "items": []}, self.stats]
        page = self.client.get("/my-listings?owner_id=other")
        self.assertIn("List your first item", page.text)
        self.assertNotIn("owner_id", self.send.call_args_list[0].kwargs["params"])
        self.assertNotIn("Delete", page.text)

    def test_ac_05_1_edit_listing(self):
        self.send.side_effect = [{"id": "owner"}, self.item, {}]
        page = self.client.get(self.path + "/edit?page=2")
        for text in ('value="Tripod"', "Three legs", 'value="8.5"', "Save changes", "/edit?page=2"):
            self.assertIn(text, page.text)
        self.assertNotIn('name="disponible"', page.text)
        response = self.client.post(self.path + "/edit?page=2", data={
            "titre": "Tall tripod", "tarif_jour": "9.99", "description": "", "owner_id": "other", "disponible": True,
        })
        self.send.assert_called_with("PATCH", "/items/7", token="owner-token",
                                     json={"titre": "Tall tripod", "description": None, "tarif_jour": "9.99"})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/my-listings?page=2&result=updated")

    def test_ac_05_2_edit_forbidden(self):
        for suffix in ("/edit", "/delete"):
            self.send.side_effect = [{"id": "other"}, self.item]
            page = self.client.get(self.path + suffix)
            self.assertEqual(page.status_code, 403)
            self.assertNotIn("Tripod", page.text)
        self.send.side_effect = ApiError(403, "interdit")
        for suffix, data in [("/edit", {"titre": "Tent", "tarif_jour": "10"}), ("/availability", {"disponible": "true"})]:
            page = self.client.post(self.path + suffix, data=data)
            self.assertEqual(page.status_code, 403)
            self.assertIn("permission", page.text)
            self.assertNotIn("interdit", page.text)

    def test_ac_05_3_public_items_and_unlist(self):
        self.send.return_value = []
        page = self.client.get("/items")
        self.assertEqual(page.status_code, 200)
        self.send.assert_called_with("GET", "/items", params={"disponible": True, "skip": 0, "limit": 21})
        response = self.client.post(self.path + "/availability", data={"disponible": "false", "titre": "Ignore"})
        self.send.assert_called_with("PATCH", "/items/7", token="owner-token", json={"disponible": False})
        self.assertIn("result=unlisted", response.headers["location"])

    def test_ac_05_4_relist_item(self):
        response = self.client.post(self.path + "/availability", data={"disponible": "true"})
        self.send.assert_called_once_with("PATCH", "/items/7", token="owner-token", json={"disponible": True})
        self.assertIn("result=relisted", response.headers["location"])

    def test_ac_05_4_relisted_item_on_second_catalog_page(self):
        items = [dict(self.item, id=i, titre=f"Tripod {i}", disponible=True) for i in range(1, 22)]
        self.send.side_effect = [items, items[20:]]
        first = self.client.get("/items")
        self.assertNotIn("Tripod 21", first.text)
        self.assertIn('href="/items?page=2"', first.text)
        second = self.client.get("/items?page=2")
        self.send.assert_called_with("GET", "/items", params={"disponible": True, "skip": 20, "limit": 21})
        self.assertIn("Tripod 21", second.text)
        self.assertIn('href="/items?page=1"', second.text)
        self.assertNotIn('rel="next"', second.text)

    def test_ac_05_5_invalid_edit(self):
        self.send.side_effect = [
            ApiError(422, [{"loc": ["body", "tarif_jour"], "msg": "Must be positive"}]),
            {"id": "owner"}, self.item,
        ]
        response = self.client.post(self.path + "/edit", data={
            "titre": "<script>", "description": "Try again", "tarif_jour": "-5",
        })
        self.assertEqual(response.status_code, 422)
        self.assertIn("Daily rate: Must be positive", response.text)
        self.assertIn('value="-5"', response.text)
        self.assertIn("Try again", response.text)
        self.assertIn("&lt;script&gt;", response.text)
        self.assertNotIn("<script>", response.text)

    def test_ac_06_1_delete_unused_item(self):
        path = self.path + "/delete"
        self.send.side_effect = [{"id": "owner"}, self.item, None]
        page = self.client.get(path)
        self.assertIn('name="confirm" value="delete"', page.text)
        self.assertIn('href="/my-listings?page=1">Cancel', page.text)
        self.assertEqual(self.client.post(path).status_code, 422)
        self.assertEqual([c.args[0] for c in self.send.call_args_list], ["GET", "GET"])
        response = self.client.post(path, data={"confirm": "delete"})
        self.send.assert_called_with("DELETE", "/items/7", token="owner-token")
        self.assertEqual(response.status_code, 303)
        self.assertIn("result=deleted", response.headers["location"])

    def test_ac_06_2_new_booking_prevents_stale_delete(self):
        self.send.side_effect = [ApiError(409, "conflict"), self.listings, self.stats]
        response = self.client.post(self.path + "/delete", data={"confirm": "delete"})
        page = self.client.get(response.headers["location"])
        self.assertIn("You can unlist it", page.text)
        self.assertNotIn("Listing deleted.", page.text)

    def test_ac_06_3_delete_forbidden(self):
        self.send.side_effect = ApiError(403, "interdit")
        response = self.client.post(self.path + "/delete", data={"confirm": "delete"})
        self.assertEqual(response.status_code, 403)
        self.assertIn("permission", response.text)
        self.assertNotIn("interdit", response.text)

    def test_create_form_still_lists_available_items(self):
        page = self.client.get("/items/new")
        self.assertIn('name="disponible" checked', page.text)
        self.assertIn('action="/items"', page.text)
        self.assertIn(">Create</button>", page.text)
        self.assertNotIn("Save changes", page.text)
