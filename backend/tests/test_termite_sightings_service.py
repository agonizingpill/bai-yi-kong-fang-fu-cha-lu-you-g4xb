from datetime import date, timedelta

import pytest
from fastapi import HTTPException

from domain import termite_sightings_service as service
from domain.termite_sightings_model import termite_sightings

OPERATOR = {'sub': 'operator@demo.test', 'role': 'operator'}
REVIEWER = {'sub': 'reviewer@demo.test', 'role': 'reviewer'}
OTHER = {'sub': 'operator2@demo.test', 'role': 'operator'}


def _booked(conn, room='ROOM-22', n=10, counts=None):
    start = date(2090, 1, 1)
    counts = counts or [10 + (i % 5) for i in range(n)]
    for i in range(n):
        conn.execute(termite_sightings.insert().values(
            code=f'{room}-H{i:02d}', room_code=room,
            visit_day=(start + timedelta(days=7 * i)).isoformat(),
            photo_receipt=f'PHOTO-{room}-{i:02d}', desk_note='历史',
            initial_count=counts[i], initial_by=OPERATOR['sub'],
            recount_count=None, recount_by=None,
            final_count=counts[i], finalized_by=OPERATOR['sub'],
            estimate=None, holdout_mae=None, sample_size=i, status='已入账'))


def _register(conn, day, count, code='TS-NEW', room='ROOM-22', user=OPERATOR, note='现场点数'):
    from domain.termite_sightings_schemas import RegisterSighting
    payload = RegisterSighting(code=code, room_code=room, visit_day=day,
                               count=count, photo_receipt=f'PHOTO-{code}', desk_note=note)
    return service.register_sighting(conn, user, payload)


def test_first_registration_without_history_is_held(conn):
    row = _register(conn, '2090-06-01', 12)
    assert row['status'] == '待复点'
    assert row['routed_to_recount'] is True
    assert row['final_count'] is None


def test_close_count_books_directly(conn):
    _booked(conn)
    row = _register(conn, '2090-09-01', 12)
    assert row['status'] == '已入账'
    assert row['final_count'] == 12
    assert row['finalized_by'] == OPERATOR['sub']


def test_outlier_count_is_held(conn):
    _booked(conn)
    row = _register(conn, '2090-09-01', 999)
    assert row['status'] == '待复点'
    assert row['final_count'] is None


def test_initial_counter_cannot_recount_own_sighting(conn):
    row = _register(conn, '2090-06-01', 30)
    from domain.termite_sightings_schemas import RecountSighting
    payload = RecountSighting(code=row['code'], photo_receipt=row['photo_receipt'], recount_count=30)
    with pytest.raises(HTTPException) as exc:
        service.recount_sighting(conn, OPERATOR, payload)
    assert exc.value.status_code == 409


def test_recount_masks_initial_count_before_submission(conn):
    row = _register(conn, '2090-06-01', 30)
    view = service.visible_rows(conn, OTHER)
    held = next(item for item in view if item['code'] == row['code'])
    assert held['status'] == '待复点'
    assert held['initial_count'] is None  # 复点员交卷前看不到初点数


def test_same_recount_books_and_holds_window_release(conn):
    row = _register(conn, '2090-06-01', 30)
    from domain.termite_sightings_schemas import RecountSighting
    payload = RecountSighting(code=row['code'], photo_receipt=row['photo_receipt'], recount_count=30)
    updated = service.recount_sighting(conn, OTHER, payload)
    assert updated['status'] == '已入账'
    assert updated['final_count'] == 30


def test_diverging_recount_waits_for_reviewer(conn):
    row = _register(conn, '2090-06-01', 30)
    from domain.termite_sightings_schemas import RecountSighting, AdjudicateSighting
    payload = RecountSighting(code=row['code'], photo_receipt=row['photo_receipt'], recount_count=22)
    updated = service.recount_sighting(conn, OTHER, payload)
    assert updated['status'] == '复点分歧'
    assert updated['final_count'] is None

    adj = service.adjudicate_sighting(
        conn, REVIEWER, AdjudicateSighting(code=row['code'], final_count=24))
    assert adj['status'] == '已定数'
    assert adj['final_count'] == 24


def test_only_reviewer_adjudicates_enforced_at_api_layer(conn):
    # 角色拦截统一在 API 层（core.auth.allow），服务层只校验业务状态；
    # 403 行为见 tests/test_termite_sightings_api.py
    row = _register(conn, '2090-06-01', 30)
    from domain.termite_sightings_schemas import RecountSighting, AdjudicateSighting
    service.recount_sighting(conn, OTHER,
        RecountSighting(code=row['code'], photo_receipt=row['photo_receipt'], recount_count=22))
    adj = service.adjudicate_sighting(
        conn, OPERATOR, AdjudicateSighting(code=row['code'], final_count=24))
    assert adj['status'] == '已定数'


def test_first_completed_recount_wins_second_is_rejected(conn):
    row = _register(conn, '2090-06-01', 30)
    from domain.termite_sightings_schemas import RecountSighting
    first = RecountSighting(code=row['code'], photo_receipt=row['photo_receipt'], recount_count=30)
    service.recount_sighting(conn, OTHER, first)
    # 同一单的第二次复点提交：单据已离开待复点，只认先办妥的一份
    with pytest.raises(HTTPException) as exc:
        service.recount_sighting(conn, REVIEWER, first)
    assert exc.value.status_code == 409


def test_recount_requires_original_photo(conn):
    row = _register(conn, '2090-06-01', 30)
    from domain.termite_sightings_schemas import RecountSighting
    payload = RecountSighting(code=row['code'], photo_receipt='PHOTO-WRONG', recount_count=30)
    with pytest.raises(HTTPException) as exc:
        service.recount_sighting(conn, OTHER, payload)
    assert exc.value.status_code == 409


def test_pending_record_blocks_same_day_window(conn):
    _register(conn, '2090-06-01', 30, code='TS-A')
    with pytest.raises(HTTPException) as exc:
        _register(conn, '2090-06-01', 31, code='TS-B')
    assert exc.value.status_code == 409


def test_pending_record_excluded_from_fitting_samples(conn):
    _booked(conn, n=10)
    held = _register(conn, '2090-09-01', 999, code='TS-HOLD')
    assert held['status'] == '待复点'
    # 之后新登记用的拟合样本只能看到 10 条已入账，待定单不参与
    observations = service._booked_observations(conn, 'ROOM-22', '2090-10-01')
    assert len(observations) == 10
    assert all(item['code'] != 'TS-HOLD' for item in observations)


def test_status_overview_reports_pending_window(conn):
    _register(conn, '2090-06-01', 30, code='TS-A')
    overview = service.status_overview(conn)
    assert overview['window_held'] is True
    assert overview['by_status'].get('待复点') == 1
    assert overview['pending'][0]['code'] == 'TS-A'
