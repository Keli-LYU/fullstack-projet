from urllib.parse import urlencode

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api_client import ApiError
from app.auth import COOKIE_SECURE, COOKIE_TOKEN, local_path
from app.routers import account, auth, items, loans, reservations
from app.templating import BASE_DIR, templates

app = FastAPI(title="GearShare — frontend")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
app.include_router(auth.router)
app.include_router(account.router)
app.include_router(items.router)
app.include_router(loans.router)
app.include_router(reservations.router)


@app.get("/")
def home() -> RedirectResponse:
    return RedirectResponse("/items", status_code=303)


@app.exception_handler(ApiError)
def api_error_page(request: Request, exc: ApiError):
    if exc.status_code == 401:
        target = request.url.path if request.method == "GET" else "/items"
        if request.method == "POST" and request.url.path.startswith("/account/"):
            target = "/account"
        elif request.method == "POST" and request.url.path.startswith("/my-loans/"):
            target = "/my-loans"
        elif request.method == "POST" and request.url.path.startswith("/my-listings/"):
            target = "/my-listings"
        elif request.method == "POST" and request.url.path == "/items":
            target = "/items/new"
        elif request.method == "POST" and "/reservations" in request.url.path and "item_id" in request.path_params:
            target = f"/items/{request.path_params['item_id']}"
        response = RedirectResponse("/connexion?" + urlencode({"suivant": local_path(target)}), status_code=303)
        response.delete_cookie(COOKIE_TOKEN, path="/", httponly=True, secure=COOKIE_SECURE, samesite="lax")
        return response
    messages = {
        403: "You do not have permission to do that.",
        404: "We could not find that page.",
        503: "The service is temporarily unavailable. Please try again later.",
    }
    message = messages.get(exc.status_code, "Something went wrong.")
    return templates.TemplateResponse(
        request, "erreur.html", {"message": message}, status_code=exc.status_code
    )
