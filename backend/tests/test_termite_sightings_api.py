import os

os.environ.setdefault('DATABASE_URL', 'sqlite://')
os.environ.setdefault('REDIS_URL', 'redis://localhost:6379/0')
os.environ.setdefault('JWT_SECRET', 'test-secret')

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from core import db
from core.db import metadata
from domain import termite_sightings_api as api
from domain.termite_sightings_schemas import (
    AdjudicateSighting, RecountSighting, RegisterSighting)

OPERATOR = {'sub': 'operator@demo.test', 'role': 'operator'}
REVIEWER = {'sub': 'reviewer@demo.test', 'role': 'reviewer'}
OTHER = {'sub': 'operator2@demo.test', 'role': 'operator'}


@pytest.fixture()
def engine():
    eng = create_engine('sqlite://', connect_args={'check_same_thread': False},
                        poolclass=StaticPool)
    metadata.create_all(eng)
    db.engine = eng
    yield eng
    eng.dispose()


def _register(**over):
    data = RegisterSighting(code='TS-1', room_code='ROOM-22', visit_day='2090-06-01',
                            count=30, photo_receipt='PHOTO-TS-1', desk_note='现场')
    return api.register_sighting(data, user=over.get('user', OPERATOR))


def test_viewer_cannot_register(engine):
    viewer = {'sub': 'viewer@demo.test', 'role': 'viewer'}
    with pytest.raises(HTTPException) as exc:
        api.register_sighting(RegisterSighting(
            code='TS-X', room_code='ROOM-22', visit_day='2090-06-01',
            count=1, photo_receipt='PHOTO-TS-X', desk_note='x'), user=viewer)
    assert exc.value.status_code == 403


def test_operator_cannot_adjudicate(engine):
    _register()  # 无历史 → 样本不足 → 待复点
    api.recount_sighting(RecountSighting(
        code='TS-1', photo_receipt='PHOTO-TS-1', recount_count=22), user=OTHER)
    with pytest.raises(HTTPException) as exc:
        api.adjudicate_sighting(AdjudicateSighting(code='TS-1', final_count=24), user=OPERATOR)
    assert exc.value.status_code == 403
    # 复核员可以定数
    row = api.adjudicate_sighting(AdjudicateSighting(code='TS-1', final_count=24), user=REVIEWER)
    assert row['status'] == '已定数' and row['final_count'] == 24


def test_held_sighting_masks_initial_count_in_listing(engine):
    _register()
    rows = api.list_sightings(user=OTHER)
    held = next(item for item in rows if item['code'] == 'TS-1')
    assert held['status'] == '待复点'
    assert held['initial_count'] is None
    # 入账后初点数恢复可见
    api.recount_sighting(RecountSighting(
        code='TS-1', photo_receipt='PHOTO-TS-1', recount_count=30), user=OTHER)
    booked = next(item for item in api.list_sightings(user=OTHER) if item['code'] == 'TS-1')
    assert booked['status'] == '已入账' and booked['initial_count'] == 30


def test_status_endpoint_reports_window(engine):
    _register()
    overview = api.sighting_status(user=OPERATOR)
    assert overview['window_held'] is True
    assert overview['by_status'].get('待复点') == 1
