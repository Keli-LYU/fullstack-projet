from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.api_client import ApiError, api_client
from app.auth import COOKIE_SECURE, COOKIE_TOKEN, Token
from app.templating import templates

router = APIRouter(prefix="/account")


def account_page(request, token, *, display_name=None, saved=False, profile_error=None,
                 password_error=None, status_code=200):
    account = api_client.me(token=token)
    return templates.TemplateResponse(request, "account/profile.html", {
        "account": account,
        "display_name": account["display_name"] if display_name is None else display_name,
        "profile_error": profile_error, "password_error": password_error, "saved": saved,
    }, status_code=status_code, headers={"Cache-Control": "no-store"})


@router.get("")
def profile(request: Request, token: Token, saved: str = ""):
    return account_page(request, token, saved=saved == "1")


@router.post("/profile")
def update_profile(request: Request, token: Token, display_name: str = Form("")):
    try:
        api_client.update_profile(display_name, token=token)
    except ApiError as exc:
        errors = {
            409: "This display name is already taken.",
            422: "Enter a display name of 1 to 80 characters.",
        }
        if exc.status_code not in errors:
            raise
        return account_page(request, token, display_name=display_name,
                            profile_error=errors[exc.status_code], status_code=exc.status_code)
    return RedirectResponse("/account?saved=1", status_code=303)


@router.post("/password")
def change_password(request: Request, token: Token, current_password: str = Form(""),
                    new_password: str = Form(""), confirm_password: str = Form("")):
    if new_password != confirm_password:
        return account_page(request, token, password_error="Passwords do not match.", status_code=422)
    try:
        api_client.change_password(current_password, new_password, token=token)
    except ApiError as exc:
        errors = {
            403: "Current password is incorrect.",
            409: "Choose a password different from your current password.",
            422: "Enter your current password and a new password of 12 to 128 characters.",
        }
        if exc.status_code not in errors:
            raise
        return account_page(request, token, password_error=errors[exc.status_code], status_code=exc.status_code)
    response = RedirectResponse("/connexion?password_changed=1", status_code=303)
    response.delete_cookie(COOKIE_TOKEN, path="/", httponly=True, secure=COOKIE_SECURE, samesite="lax")
    return response
