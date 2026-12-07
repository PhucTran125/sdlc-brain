from __future__ import annotations

from sqlalchemy import Engine
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..llm.types import Response
from .models import LlmCache


class PgCache:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def get(self, key: str) -> Response | None:
        with Session(self.engine) as session:
            row = session.get(LlmCache, key)
            return Response.model_validate(row.response) if row else None

    def put(self, key: str, response: Response) -> None:
        stmt = insert(LlmCache).values(key=key, response=response.model_dump(mode="json"))
        stmt = stmt.on_conflict_do_nothing(index_elements=["key"])
        with Session(self.engine) as session:
            session.execute(stmt)
            session.commit()
