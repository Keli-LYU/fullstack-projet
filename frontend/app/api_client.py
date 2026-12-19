import os
from typing import Any

import httpx


class ApiError(Exception):
    def __init__(self, status_code: int, detail: Any):
        super().__init__(str(detail))
        self.status_code, self.detail = status_code, detail

    def messages(self):
        if isinstance(self.detail, list):
            labels = {
                "titre": "Title", "tarif_jour": "Daily rate", "display_name": "Display name",
                "date_debut": "Start date", "date_fin": "End date", "commentaire": "Comment",
            }
            messages = []
            for error in self.detail:
                field = error.get("loc", ["request"])[-1]
                if field == "display_name":
                    messages.append("Enter a display name of 1 to 80 characters.")
                elif field == "note":
                    messages.append("Select a whole number from 1 to 5.")
                elif field == "commentaire" and error.get("type") == "string_pattern_mismatch":
                    messages.append("Remove the null character from your comment.")
                else:
                    label = labels.get(field, str(field).capitalize())
                    messages.append(f"{label}: {error.get('msg', 'Invalid value')}")
            return messages
        return [str(self.detail)]

class ApiClient:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip('/')

    def _request(self, method, path, *, token=None, **kwargs):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            response = httpx.request(method, self.base_url + path, timeout=10, headers=headers, **kwargs)
        except httpx.RequestError as exc:
            raise ApiError(503, 'Service unavailable') from exc
        if response.is_error:
            try:
                detail = response.json().get('detail', response.text)
            except ValueError:
                detail = response.text
            raise ApiError(response.status_code, detail)
        return response.json() if response.content else None

    def list_items(self, *, skip, limit):
        return self._request("GET", "/items", params={"disponible": True, "skip": skip, "limit": limit})

    def my_listings(self, *, token, skip, limit):
        return self._request("GET", "/items/mine", token=token, params={"skip": skip, "limit": limit})

    def update_item(self, item_id, changes, *, token):
        return self._request("PATCH", f"/items/{item_id}", token=token, json=changes)

    def delete_item(self, item_id, *, token):
        return self._request("DELETE", f"/items/{item_id}", token=token)

    def get_item(self, item_id):
        return self._request('GET', f'/items/{item_id}')

    def create_item(self, data, *, token):
        return self._request('POST', '/items', token=token, json=data)

    def loan_history(self, *, token, role, statut, skip, limit):
        params = {"role": role, "skip": skip, "limit": limit}
        if statut != "all":
            params["statut"] = statut
        return self._request("GET", "/reservations/history", token=token, params=params)

    def loan_stats(self, *, token, role):
        return self._request("GET", "/reservations/stats", token=token, params={"role": role})

    def list_reservations(self, item_id, *, token):
        reservations = []
        limit = 100
        while True:
            page = self._request("GET", "/reservations", token=token, params={
                "item_id": item_id, "skip": len(reservations), "limit": limit,
            })
            reservations.extend(page)
            if len(page) < limit:
                return reservations

    def create_reservation(self, data, *, token):
        return self._request('POST', '/reservations', token=token, json=data)

    def cancel_reservation(self, reservation_id, statut, *, token):
        return self._request('PATCH', f'/reservations/{reservation_id}', token=token, json={'statut': statut})

    def complete_reservation(self, reservation_id, *, token):
        return self._request("POST", f"/reservations/{reservation_id}/complete", token=token)

    def create_review(self, reservation_id, note, commentaire, *, token):
        return self._request("POST", f"/reservations/{reservation_id}/avis", token=token,
                             json={"note": note, "commentaire": commentaire})

    def login(self, email, password):
        return self._request("POST", "/auth/login", data={"username": email, "password": password})

    def register(self, email, password, display_name):
        return self._request("POST", "/auth/register", json={
            "email": email, "password": password, "display_name": display_name,
        })

    def update_profile(self, display_name, *, token):
        return self._request("PATCH", "/auth/me", token=token, json={"display_name": display_name})

    def change_password(self, current_password, new_password, *, token):
        return self._request("POST", "/auth/me/password", token=token, json={
            "current_password": current_password, "new_password": new_password,
        })

    def me(self, *, token):
        return self._request("GET", "/auth/me", token=token)

api_client = ApiClient(os.environ['API_BASE_URL'])
