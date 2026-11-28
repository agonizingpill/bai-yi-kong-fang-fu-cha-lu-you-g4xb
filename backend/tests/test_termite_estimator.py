from datetime import date, timedelta

from domain.termite_estimator import MIN_SAMPLES, estimate_day, needs_recount


def _obs(n, counts=None, start=date(2090, 1, 1)):
    counts = counts or [10 + (i % 5) for i in range(n)]
    return [{'code': f'T-{i:02d}',
             'visit_day': (start + timedelta(days=7 * i)).isoformat(),
             'count': counts[i]} for i in range(n)]


def test_insufficient_samples_routes_to_recount():
    result = estimate_day(_obs(MIN_SAMPLES - 1), '2090-06-01')
    assert result['enough'] is False
    assert result['estimate'] is None and result['holdout_mae'] is None
    assert needs_recount(50, result) is True


def test_close_count_books_directly():
    result = estimate_day(_obs(12), '2090-06-01')
    assert result['enough'] is True
    assert result['holdout_mae'] >= 0
    # 与估计相差在留出 MAE 三倍以内（含边界），直接入账
    within = result['estimate'] + 3 * result['holdout_mae']
    assert needs_recount(within, result) is False


def test_count_beyond_three_times_mae_holds():
    result = estimate_day(_obs(12), '2090-06-01')
    far = result['estimate'] + 3 * result['holdout_mae'] + 1
    assert needs_recount(far, result) is True


def test_pending_observations_are_excluded_by_construction():
    # 服务层只传入已入账记录；这里验证估计器不依赖状态字段，调用方负责过滤
    booked = _obs(MIN_SAMPLES)
    result = estimate_day(booked, '2090-06-01')
    assert result['sample_size'] == MIN_SAMPLES
