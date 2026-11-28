from sqlalchemy import select

from core.records import get, insert, need, scan, update
from domain.termite_estimator import estimate_day, needs_recount
from domain.termite_sightings_model import termite_sightings

# 只有已入账 / 已定数的记录可作复约凭证或参与拟合；待复点、复点分歧一律排除。
BOOKED = ('已入账', '已定数')
PENDING = ('待复点', '复点分歧')


def _booked_observations(conn, room_code, day):
    return [{'code': row['code'], 'visit_day': row['visit_day'], 'count': row['final_count']}
            for row in scan(conn, termite_sightings)
            if row['room_code'] == room_code and row['visit_day'] < day and row['status'] in BOOKED]


def _unique_day(conn, room_code, day):
    found = conn.execute(select(termite_sightings.c.code).where(
        termite_sightings.c.room_code == room_code,
        termite_sightings.c.visit_day == day)).first()
    need(found is None, '该房当天已有实见登记，待定记录正占住当日窗口')


def register_sighting(conn, user, data):
    from domain.visit_rules import calendar_day
    day = calendar_day(data.visit_day)
    need(0 <= data.count <= 999, '点数应为 0 到 999 的非负整数')
    need(data.photo_receipt.startswith('PHOTO-'), '实见登记需要 PHOTO- 照片回执')
    existing = conn.execute(select(termite_sightings.c.code).where(
        termite_sightings.c.code == data.code)).first()
    need(existing is None, '登记编号已存在')
    _unique_day(conn, data.room_code, day)

    estimation = estimate_day(_booked_observations(conn, data.room_code, day), day)
    held = needs_recount(data.count, estimation)
    status = '待复点' if held else '已入账'
    row = insert(conn, termite_sightings,
                 code=data.code, room_code=data.room_code, visit_day=day,
                 photo_receipt=data.photo_receipt, desk_note=data.desk_note,
                 initial_count=data.count, initial_by=user['sub'],
                 recount_count=None, recount_by=None,
                 final_count=None if held else data.count,
                 finalized_by=None if held else user['sub'],
                 estimate=estimation['estimate'], holdout_mae=estimation['holdout_mae'],
                 sample_size=estimation['sample_size'], status=status)
    return row | {'routed_to_recount': held}


def recount_sighting(conn, user, data):
    row = get(conn, termite_sightings, data.code, lock=True)
    need(row['status'] == '待复点', '该单不在待复点状态，不能提交复点')
    # 初点人越权复点一律退回；复点必须由另一个人完成。
    need(row['initial_by'] != user['sub'], '初点人不能复点自己的登记，请交由另一人处理')
    need(data.photo_receipt == row['photo_receipt'], '复点必须使用原照片回执')
    need(0 <= data.recount_count <= 999, '点数应为 0 到 999 的非负整数')

    if data.recount_count == row['initial_count']:
        return update(conn, termite_sightings, data.code,
                      recount_count=data.recount_count, recount_by=user['sub'],
                      final_count=data.recount_count, finalized_by=user['sub'],
                      status='已入账')
    return update(conn, termite_sightings, data.code,
                  recount_count=data.recount_count, recount_by=user['sub'],
                  status='复点分歧')


def adjudicate_sighting(conn, user, data):
    row = get(conn, termite_sightings, data.code, lock=True)
    need(row['status'] == '复点分歧', '只有复点分歧的单据才能由复核员定数')
    need(0 <= data.final_count <= 999, '定数应为 0 到 999 的非负整数')
    return update(conn, termite_sightings, data.code,
                  final_count=data.final_count, finalized_by=user['sub'],
                  status='已定数')


def visible_rows(conn, user):
    """复点员交卷前看不到初点数：待复点单据对所有人遮蔽初点，只保留状态与原照片。"""
    rows = scan(conn, termite_sightings)
    for row in rows:
        if row['status'] == '待复点':
            row['initial_count'] = None
    return rows


def status_overview(conn):
    rows = scan(conn, termite_sightings)
    counts = {}
    for row in rows:
        counts[row['status']] = counts.get(row['status'], 0) + 1
    pending = [{'code': r['code'], 'room_code': r['room_code'], 'visit_day': r['visit_day'],
                'status': r['status'], 'photo_receipt': r['photo_receipt']}
               for r in rows if r['status'] in PENDING]
    return {'total': len(rows), 'by_status': counts,
            'window_held': len(pending) > 0, 'pending': pending}
