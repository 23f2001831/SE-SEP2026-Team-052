"""Shared validation for whole numbers in requests, including IDs stored in signed 64-bit integers."""

from typing import Annotated

from fastapi import Path
from pydantic import BeforeValidator, Field

# SQLite INTEGER and PostgreSQL BIGINT both use signed 64-bit integer ranges.
MAX_DATABASE_ID = (1 << 63) - 1


def _not_bool(value: object) -> object:
    # Python treats True as 1, so JSON true would otherwise be read as the number 1.
    if isinstance(value, bool):
        raise ValueError("Input should be a whole number, not true or false")
    return value


# Put NotBool after any Field limits: placed before them, OpenAPI shows the limits as ge/le, which JSON Schema
# ignores, instead of minimum/maximum.
NotBool = BeforeValidator(_not_bool)
# An id in a JSON body must be a JSON integer: "5", 5.0 and true are refused, as the schema says.
DatabaseId = Annotated[int, Field(ge=1, le=MAX_DATABASE_ID, strict=True)]
DatabasePathId = Annotated[int, Path(ge=1, le=MAX_DATABASE_ID)]
