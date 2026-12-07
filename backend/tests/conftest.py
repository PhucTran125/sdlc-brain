import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from sdlc_brain.db.models import Base

TEST_DB = os.environ.get(
    "KB_TEST_DATABASE_URL", "postgresql+psycopg://sdlc:sdlc@localhost:5432/sdlc_test"
)


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(TEST_DB)
    try:
        with eng.connect() as conn:
            conn.execute(text("select 1"))
    except OperationalError:
        pytest.skip("không có PostgreSQL cho test (đặt KB_TEST_DATABASE_URL)")
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(text(f'TRUNCATE "{table.name}" RESTART IDENTITY CASCADE'))
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session
        session.rollback()
