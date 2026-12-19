from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import RedirectResponse

from app.api_client import ApiError, api_client
from app.auth import Token
from app.templating import PAGE_SIZE, templates

router = APIRouter()
Page = Annotated[int, Query(ge=1, le=100_000_000)]
CATALOG_PAGE_SIZE = 20
LISTING_MESSAGES = {
    "updated": "Listing updated.",
    "unlisted": "Item unlisted. Existing reservations are unchanged.",
    "relisted": "Item listed again.",
    "deleted": "Listing deleted.",
    "history": "This item has reservation history. You can unlist it, but you cannot delete it.",
}


def detail_page(request, item_id, *, token=None, errors=None, values=None, message=None, status_code=200):
    return templates.TemplateResponse(request, "items/detail.html", {
        "item": api_client.get_item(item_id),
        "viewer": api_client.me(token=token) if token else None,
        "reservations": api_client.list_reservations(item_id, token=token) if token else [],
        "errors": errors or [], "values": values or {}, "message": message,
    }, status_code=status_code)


@router.get("/items")
def list_items(request: Request, page: Page = 1):
    # Request one extra item to tell whether another page exists.
    items = api_client.list_items(skip=(page - 1) * CATALOG_PAGE_SIZE, limit=CATALOG_PAGE_SIZE + 1)
    return templates.TemplateResponse(request, "items/list.html", {
        "items": items[:CATALOG_PAGE_SIZE], "page": page, "has_next": len(items) > CATALOG_PAGE_SIZE,
    })


@router.get("/items/new")
def new_item(request: Request):
    return templates.TemplateResponse(request, "items/form.html", {"values": {"disponible": True}, "errors": []})


@router.post("/items")
def create_item(request: Request, token: Token, titre: str = Form(""), description: str = Form(""),
                tarif_jour: str = Form(""), disponible: bool = Form(False)):
    values = {"titre": titre, "description": description or None,
              "tarif_jour": tarif_jour, "disponible": disponible}
    try:
        item = api_client.create_item(values, token=token)
    except ApiError as exc:
        if exc.status_code != 422:
            raise
        return templates.TemplateResponse(request, "items/form.html",
            {"values": values, "errors": exc.messages()}, status_code=422)
    return RedirectResponse(f"/items/{item['id']}", status_code=303)


@router.get("/items/{item_id}")
def get_item(request: Request, item_id: int, token: Token, message: str | None = None):
    return detail_page(request, item_id, token=token, message=message)


def return_to_listings(page, result):
    return RedirectResponse("/my-listings?" + urlencode({"page": page, "result": result}), status_code=303)


@router.get("/my-listings")
def my_listings(request: Request, token: Token, page: Page = 1, result: str = ""):
    listings = api_client.my_listings(token=token, skip=(page - 1) * PAGE_SIZE, limit=PAGE_SIZE)
    last_page = max(1, (listings["total"] + PAGE_SIZE - 1) // PAGE_SIZE)
    if page > last_page:
        return return_to_listings(last_page, result)
    stats = api_client.loan_stats(token=token, role="owner")
    return templates.TemplateResponse(request, "items/mine.html", {
        **listings, "completed": stats["terminee"], "page": page, "last_page": last_page,
        "message": LISTING_MESSAGES.get(result), "conflict": result == "history",
    }, headers={"Cache-Control": "no-store"})


def owned_item(item_id, token):
    viewer = api_client.me(token=token)
    item = api_client.get_item(item_id)
    if item["owner_id"] != viewer["id"]:
        raise ApiError(403, "Only the owner can manage this item.")
    return item


@router.get("/my-listings/{item_id}/edit")
def edit_item(request: Request, item_id: int, token: Token, page: Page = 1):
    return templates.TemplateResponse(request, "items/form.html", {
        "values": owned_item(item_id, token), "item_id": item_id, "page": page, "errors": [],
    }, headers={"Cache-Control": "no-store"})


@router.post("/my-listings/{item_id}/edit")
def save_item(request: Request, item_id: int, token: Token, page: Page = 1,
              titre: str = Form(""), description: str = Form(""), tarif_jour: str = Form("")):
    changes = {"titre": titre, "description": description or None, "tarif_jour": tarif_jour}
    try:
        api_client.update_item(item_id, changes, token=token)
    except ApiError as exc:
        if exc.status_code != 422:
            raise
        owned_item(item_id, token)
        return templates.TemplateResponse(request, "items/form.html", {
            "values": changes, "item_id": item_id, "page": page, "errors": exc.messages(),
        }, status_code=422, headers={"Cache-Control": "no-store"})
    return return_to_listings(page, "updated")


@router.post("/my-listings/{item_id}/availability")
def change_availability(item_id: int, token: Token, disponible: bool = Form(...), page: Page = 1):
    api_client.update_item(item_id, {"disponible": disponible}, token=token)
    return return_to_listings(page, "relisted" if disponible else "unlisted")


@router.get("/my-listings/{item_id}/delete")
def confirm_delete(request: Request, item_id: int, token: Token, page: Page = 1):
    return templates.TemplateResponse(request, "items/delete.html", {
        "item": owned_item(item_id, token), "page": page,
    }, headers={"Cache-Control": "no-store"})


@router.post("/my-listings/{item_id}/delete")
def delete_item(item_id: int, token: Token, confirm: Literal["delete"] = Form(...), page: Page = 1):
    try:
        api_client.delete_item(item_id, token=token)
    except ApiError as exc:
        if exc.status_code != 409:
            raise
        return return_to_listings(page, "history")
    return return_to_listings(page, "deleted")
