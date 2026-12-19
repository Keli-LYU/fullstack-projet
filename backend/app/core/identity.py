from uuid import UUID

from uuid6 import uuid7


def new_user_id() -> UUID:
    return uuid7()


def normalize_display_name(value: str) -> str:
    name = value.strip()
    if not 1 <= len(name) <= 80 or "\x00" in name:
        raise ValueError("Enter a display name of 1 to 80 characters without null characters.")
    return name


def display_name_key(value: str) -> str:
    return normalize_display_name(value).casefold()
