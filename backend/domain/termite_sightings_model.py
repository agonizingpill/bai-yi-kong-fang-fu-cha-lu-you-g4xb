from sqlalchemy import CheckConstraint, Column, Integer, String, Table, UniqueConstraint

from core.db import metadata


# 状态机：
#   待复点   —— 初点偏离留出 MAE 三倍、或样本不足，占住当日窗口
#   已入账   —— 初点直接入账，或复点与初点一致
#   复点分歧 —— 两人点数不一致，等待复核员定数
#   已定数   —— 复核员裁定后入账
termite_sightings = Table('termite_sightings', metadata,
    Column('code', String(64), primary_key=True),
    Column('room_code', String(160), nullable=False),
    Column('visit_day', String(160), nullable=False),
    Column('photo_receipt', String(160), nullable=False, unique=True),
    Column('desk_note', String(160), nullable=False),
    Column('initial_count', Integer, nullable=False),
    Column('initial_by', String(100), nullable=False),
    Column('recount_count', Integer, nullable=True),
    Column('recount_by', String(100), nullable=True),
    Column('final_count', Integer, nullable=True),
    Column('finalized_by', String(100), nullable=True),
    Column('estimate', Integer, nullable=True),
    Column('holdout_mae', Integer, nullable=True),
    Column('sample_size', Integer, nullable=False),
    Column('status', String(160), nullable=False),
    UniqueConstraint('room_code', 'visit_day', name='uq_termite_room_day'),
    CheckConstraint('initial_count >= 0'),
    CheckConstraint('sample_size >= 0'),
    CheckConstraint("status IN ('待复点','已入账','复点分歧','已定数')"),
    CheckConstraint("(status='待复点' AND recount_count IS NULL AND recount_by IS NULL AND final_count IS NULL) "
                    "OR (status='已入账' AND final_count IS NOT NULL AND finalized_by IS NOT NULL) "
                    "OR (status='复点分歧' AND recount_count IS NOT NULL AND recount_by IS NOT NULL AND final_count IS NULL) "
                    "OR (status='已定数' AND recount_count IS NOT NULL AND final_count IS NOT NULL AND finalized_by IS NOT NULL)"),
)
