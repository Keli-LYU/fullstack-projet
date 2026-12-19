from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app.api_client import ApiError, api_client
from app.auth import Token
from app.templating import PAGE_SIZE, templates

router = APIRouter(prefix="/my-loans")

RESULTS = {
    "cancelled": "Reservation cancelled.",
    "completed": "Loan completed.",
    "conflict": "This loan has already been completed or cancelled.",
}


class LoanView(BaseModel):
    role: Literal["borrower", "owner"] = "borrower"
    statut: Literal["all", "active", "terminee", "annulee"] = "all"
    page: int = Field(default=1, ge=1, le=100_000_000)
    result: str = ""

    def url(self, *, page, result=""):
        params = {"role": self.role, "statut": self.statut, "page": page}
        if result:
            params["result"] = result
        return "/my-loans?" + urlencode(params)


@router.get("")
def my_loans(request: Request, token: Token, view: Annotated[LoanView, Query()]):
    stats = api_client.loan_stats(token=token, role=view.role)
    total = sum(stats.values()) if view.statut == "all" else stats[view.statut]
    last_page = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    if view.page > last_page:
        return RedirectResponse(view.url(page=last_page, result=view.result), status_code=303)
    loans = api_client.loan_history(token=token, role=view.role, statut=view.statut,
                                    skip=(view.page - 1) * PAGE_SIZE, limit=PAGE_SIZE)
    return templates.TemplateResponse(request, "loans/history.html", {
        "view": view, "stats": stats, "loans": loans, "last_page": last_page, "total": total,
        "message": RESULTS.get(view.result),
    }, headers={"Cache-Control": "no-store"})


@router.post("/{reservation_id}/{action}")
def manage_loan(reservation_id: int, action: Literal["cancel", "complete"], token: Token,
                view: Annotated[LoanView, Query()]):
    # The view only determines the return page. The API authorizes the action.
    try:
        if action == "complete":
            api_client.complete_reservation(reservation_id, token=token)
            result = "completed"
        else:
            api_client.cancel_reservation(reservation_id, "annulee", token=token)
            result = "cancelled"
    except ApiError as exc:
        if exc.status_code != 409:
            raise
        result = "conflict"
    return RedirectResponse(view.url(page=view.page, result=result), status_code=303)
