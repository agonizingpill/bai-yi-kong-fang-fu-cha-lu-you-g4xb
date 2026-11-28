import os

os.environ.setdefault('DATABASE_URL', 'sqlite://')
os.environ.setdefault('REDIS_URL', 'redis://localhost:6379/0')
os.environ.setdefault('JWT_SECRET', 'test-secret')

import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from core import db
from core.db import metadata


@pytest.fixture()
def conn():
    engine = create_engine(
        'sqlite://',
        connect_args={'check_same_thread': False},
        poolclass=StaticPool,
    )
    metadata.create_all(engine)
    db.engine = engine
    with engine.begin() as connection:
        yield connection
    engine.dispose()
