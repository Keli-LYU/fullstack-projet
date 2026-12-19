from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator


def reject_boolean_price(value):
    if isinstance(value, bool):
        # Pydantic handles ValueError as a validation failure. TypeError would escape as a 500.
        raise ValueError("tarif_jour must be a positive finite number, not a boolean")  # noqa: TRY004
    return value


DailyRate = Annotated[
    float,
    Field(gt=0, le=999999.99, multiple_of=0.01, allow_inf_nan=False),
    BeforeValidator(reject_boolean_price),
]


class ItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    titre: str = Field(min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    tarif_jour: DailyRate
    disponible: bool = True


class ItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    titre: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    tarif_jour: DailyRate | None = None
    disponible: bool | None = None

    @field_validator("titre", "tarif_jour", "disponible")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class OwnerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    display_name: str


class ItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    owner_id: UUID
    owner: OwnerRead
    id: int
    titre: str
    description: str | None
    tarif_jour: float
    disponible: bool


class ItemDetail(ItemRead):
    rating_average: float | None
    review_count: int


class ListingsQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skip: int = Field(default=0, ge=0, le=2_147_483_647)
    limit: int = Field(default=20, ge=1, le=100)


class Listing(BaseModel):
    id: int
    titre: str
    tarif_jour: float
    disponible: bool
    has_reservations: bool


class MyListings(BaseModel):
    total: int
    available: int
    items: list[Listing]
