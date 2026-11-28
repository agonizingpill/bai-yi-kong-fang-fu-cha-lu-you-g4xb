from datetime import date
from math import expm1, log1p

import numpy as np
from sklearn.linear_model import LinearRegression


# 少于该数量的更早实见视为样本不足，直接留待复点
MIN_SAMPLES = 8


def _gap(newer, older):
    return (date.fromisoformat(newer) - date.fromisoformat(older)).days


def _features(previous_count, gap_days):
    return [log1p(previous_count), log1p(gap_days)]


def estimate_day(observations, target_day):
    """用同一房间更早的已入账实见，估计 target_day 当天的白蚁数。

    observations 仅包含已入账记录（待定记录不得参与拟合），按日期排序，
    每行含 visit_day 与 count。返回留出 MAE、样本量与当天估计值（均为整数口径）。
    """
    rows_in = sorted(observations, key=lambda row: (row['visit_day'], row['code']))
    sample_size = len(rows_in)
    if sample_size < MIN_SAMPLES:
        return {'enough': False, 'sample_size': sample_size, 'estimate': None, 'holdout_mae': None}

    pairs = [
        (_features(past['count'], _gap(current['visit_day'], past['visit_day'])),
         log1p(current['count']))
        for past, current in zip(rows_in, rows_in[1:])
    ]
    hold = max(3, len(pairs) // 5)
    train = pairs[:-hold]
    model = LinearRegression().fit([x for x, _ in train], [y for _, y in train])
    validation_x = [x for x, _ in pairs[-hold:]]
    actual = np.expm1([y for _, y in pairs[-hold:]])
    estimates = np.maximum(0, np.expm1(np.clip(model.predict(validation_x), 0, 9)))
    holdout_mae = int(round(float(np.mean(np.abs(actual - estimates)))))

    model.fit([x for x, _ in pairs], [y for _, y in pairs])
    newest = rows_in[-1]
    gap_days = _gap(target_day, newest['visit_day'])
    prediction = max(0., expm1(float(np.clip(
        model.predict([_features(newest['count'], gap_days)])[0], 0, 9))))
    return {'enough': True, 'sample_size': sample_size,
            'estimate': int(round(prediction)), 'holdout_mae': holdout_mae}


def needs_recount(count, estimate_result):
    """样本不足，或点数与估计相差超过留出 MAE 的三倍，则留待复点。"""
    if not estimate_result['enough']:
        return True
    return abs(count - estimate_result['estimate']) > 3 * estimate_result['holdout_mae']
