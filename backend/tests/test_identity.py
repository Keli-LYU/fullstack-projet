from uuid import UUID

import pytest

from app.core.identity import display_name_key, new_user_id, normalize_display_name


def test_new_user_ids_are_distinct_uuid7s():
    ids = {new_user_id() for _ in range(100)}
    assert len(ids) == 100
    assert all(UUID(str(value)).version == 7 for value in ids)


@pytest.mark.parametrize(("first", "second"), [
    (" Alice ", "alice"), ("\tStraße", "STRASSE\n"), (" Éva", "éva"),
])
def test_key_ignores_outer_whitespace_and_case_but_display_preserves_case(first, second):
    assert display_name_key(first) == display_name_key(second)
    assert normalize_display_name(first) == first.strip()


def test_display_limit_before_casefold_expansion():
    assert normalize_display_name(" " + "ß" * 80) == "ß" * 80
    assert display_name_key("ß" * 80) == "ss" * 80


@pytest.mark.parametrize("value", ["", " \t\n", "a\0b", "a" * 81])
def test_invalid_display_names(value):
    with pytest.raises(ValueError):
        normalize_display_name(value)
