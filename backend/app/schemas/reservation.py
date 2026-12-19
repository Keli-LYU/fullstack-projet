from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

LoanStatus = Literal["active", "annulee", "terminee"]


class ReservationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: int = Field(ge=1)
    date_debut: date
    date_fin: date

    @model_validator(mode="after")
    def validate_dates(self):
        if self.date_fin <= self.date_debut:
            raise ValueError("date_fin doit etre strictement posterieure a date_debut")
        return self


class ReservationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    borrower_id: UUID
    id: int
    item_id: int
    date_debut: date
    date_fin: date
    statut: LoanStatus


class ReservationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    statut: Literal["annulee"]


class ReservationListEntry(ReservationRead):
    has_review: bool


class LoanScope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["borrower", "owner"] = "borrower"


class LoanStats(BaseModel):
    active: int
    terminee: int
    annulee: int


class HistoryQuery(LoanScope):
    statut: LoanStatus | None = None
    skip: int = Field(default=0, ge=0, le=2_147_483_647)
    limit: int = Field(default=20, ge=1, le=100)


class LoanEntry(BaseModel):
    id: int
    item_id: int
    titre: str
    other_party: str
    date_debut: date
    date_fin: date
    statut: LoanStatus
    has_review: bool
