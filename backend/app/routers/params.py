"""Query parameter types shared by several routers."""

from typing import Annotated

from fastapi import Query

PageSize = Annotated[int, Query(ge=1, le=200, alias="pageSize")]
Cursor = Annotated[str | None, Query()]
Search = Annotated[str | None, Query(max_length=100)]


def like(term: str) -> str:
    """A contains-pattern in which the user's % and _ are ordinary characters."""
    escaped = term.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
