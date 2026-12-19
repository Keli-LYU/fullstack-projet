from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.deps import credentials_error
from app.core.exceptions import (
    BusinessError,
    Conflict,
    Forbidden,
    InvalidSession,
    NotFound,
)
from app.routers import auth, items, reservations

app = FastAPI(title='GearShare API', version='0.3.0')
app.include_router(auth.router)
app.include_router(items.router)
app.include_router(reservations.router)

@app.exception_handler(BusinessError)
def business_error(request: Request, exc: BusinessError):
    if isinstance(exc, InvalidSession):
        error = credentials_error()
        return JSONResponse({"detail": error.detail}, status_code=error.status_code, headers=error.headers)
    status = 404 if isinstance(exc, NotFound) else 409 if isinstance(exc, Conflict) else 403 if isinstance(exc, Forbidden) else 400
    return JSONResponse({'detail': str(exc)}, status_code=status)

@app.get('/health', tags=['monitoring'])
def health() -> dict[str, str]:
    return {'status': 'ok'}


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, exc: RequestValidationError):
    # Never echo raw credentials, including invalid registration passwords.
    errors = [{key: value for key, value in error.items() if key not in ("input", "ctx")}
              for error in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)
