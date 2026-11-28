# 白蚁空房复查路由

松苔房屋养护队的空房观察与钥匙复约工作席。工作人员区分实见零与无法观察的窗口，估计再访时的活动记录，并核对房主权限和照片回执。

## 现场工作与联系人

模拟客户为松苔房屋养护队。房室活动观察、上次复查间隔、滞后回归、钥匙交接复约；房主拒入的空白窗口不能记零观测。

- 空房与授权簿 `vacant_rooms`，字段为 `building`（业主单位）、`room`（空房门牌）、`contact_ref`（归档联系人）、`key_tag`（钥匙牌）、`permit_ref`（书面授权）、`permit_until`（授权截止）、`status`（授权状态）。模型约束位于 `backend/domain/vacant_rooms_model.py`，规则位于 `vacant_rooms_service.py`。
- 观察窗口与拒入 `visit_windows`，字段为 `room_code`（空房）、`visit_day`（预约日期）、`activity_count`（实见活动数）、`status`（观察状态）、`photo_receipt`（照片回执）、`desk_note`（观察或拒入记录）。模型约束位于 `backend/domain/visit_windows_model.py`，规则位于 `visit_windows_service.py`。
- 复访间隔簿 `return_forecasts`，字段为 `room_code`（空房）、`target_day`（拟复访日期）、`prediction`（估计实见活动数）、`lag_count`（最近一次实见值）、`gap_days`（距最近实见天数）、`holdout_mae`（末段留出 MAE）、`skipped_refusals`（跳过的拒入窗口数）、`token`（后台评估凭证）。模型约束位于 `backend/domain/return_forecasts_model.py`，规则位于 `return_forecasts_service.py`。
- 再授权与钥匙交接 `key_handoffs`，字段为 `room_code`（空房）、`forecast`（复查签认）、`proof_visit`（照片来源观察）、`permit_snapshot`（本次书面授权快照）、`visit_date`（拟交接日期）、`key_tag`（钥匙交接牌）、`team_member`（带钥负责人）、`status`（交接状态）、`receipt`（钥匙回单）。模型约束位于 `backend/domain/key_handoffs_model.py`，规则位于 `key_handoffs_service.py`。
- 白蚁实见点数复核 `termite_sightings`，字段为 `room_code`（房间）、`visit_day`（实见日期）、`photo_receipt`（原照片回执）、`initial_count`/`initial_by`（初点数与初点人）、`recount_count`/`recount_by`（复点数与复点人）、`final_count`/`finalized_by`（入账数与定数/入账人）、`estimate`、`holdout_mae`、`sample_size`（当天估计、留出 MAE 与拟合样本量）、`status`（待复点/已入账/复点分歧/已定数）。模型约束位于 `backend/domain/termite_sightings_model.py`，规则位于 `termite_sightings_service.py`，估计算子位于 `termite_estimator.py`。

### 实见点数复核规则

养护员登记实见时，系统用该房间更早的**已入账**实见，按对数线性滞后回归（与复访估计同一算子，整数计数口径）估计当天白蚁数并报告末段留出 MAE：

1. 点数与估计相差超过留出 MAE 的三倍，或更早实见样本不足（少于 8 次），单据转为`待复点`，留待**另一个人**凭原照片复点；其余直接`已入账`。
2. 初点人复点自己的单据一律退回（409）；`待复点`单据对所有人遮蔽 `initial_count`，复点员交卷前看不到初点数。
3. 复点必须提交原照片回执。同一单同时/重复提交复点，只认先办妥的一份——单据离开`待复点`后再次提交即被拒绝（行锁 + 状态校验）。
4. 两次点数相同则`已入账`；不一致转`复点分歧`，由复核员定数后变`已定数`。
5. `待复点`/`复点分歧`等待定记录占住该房当日窗口（同房间同日唯一），且不参与拟合、不能作复约凭证；只有`已入账`/`已定数`进入历史样本。处理状态可在工作台 `/termite_sightings/status` 查询。

团队为模拟的8 人房屋养护班，安排空房复查及房东授权。

养护员用钥匙簿和图片群消息管理复查。拒入日期容易被写成无活动，旧授权继续被引用，钥匙借出与归还难核对。

房东许可和房室观察记录进入复约，下游领钥人使用最新授权快照并签归还。

### 一天的业务操作

1. 08:40 核对榉园东院 ROOM-17 与钥匙柜 KEY-017。
2. 09:10 为 2090-03-22 的零观察登记 PHOTO-QA-ZERO，确认进房许可。
3. 10:05 2090-03-24 的约窗被房主拒绝，记入 V-REFUSE-QA，空房权限挂起。
4. 11:00 计算 2090-04-05 的复访模型并由负责人签认，继续保留三次拒入记录。
5. 13:10 收到 AUTH-NEW-17 房主重新授权，复核拒入记录不能成为照片凭证。
6. 13:45 以 PHOTO-QA-ZERO 复约，房主授权变更后撤销旧复约，重新核对 KEY-017 后签出钥匙。
7. 16:00 柜台核对 KEYRET-017 并归还钥匙。

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

打开 `http://127.0.0.1:18318`。FastAPI OpenAPI 在 `http://127.0.0.1:19318/docs`。
Compose 运行 Nginx、Python FastAPI、独立 Redis 消费进程、SQL 数据库和 Redis，SQL 与 Redis 使用命名卷。
本机开发时，在 Python 3.11 环境安装 `backend/requirements.txt` 后从 backend 目录运行 `uvicorn core.app:app`。须提供 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`，`SEED_DEMO` 控制演示初始化。

| 演示账号 | 权限 |
|---|---|
| operator@demo.test | 提交领域记录和计算请求 |
| reviewer@demo.test | 提交记录并执行有业务约束的复核操作 |
| viewer@demo.test | 浏览业务台账 |

三个本地演示账号均使用 `DemoC0de!2026`。角色在 `backend/core/roles.py` 和 `frontend/src/store.js` 中声明。计算状态在 worker、queueing、API 和同一前端 store 中使用。

## 页面与接口

| 业务任务 | FastAPI 路由 | 页面 |
|---|---|---|
| 空房与授权簿 | `/vacant_rooms` /vacant_rooms/renew-permit | `frontend/src/pages/vacant_rooms.js` |
| 观察窗口与拒入 | `/visit_windows` /visit_windows/record-count，/visit_windows/register-refusal | `frontend/src/pages/visit_windows.js` |
| 复访间隔簿 | `/return_forecasts` /return_forecasts/fit-return，/return_forecasts/sign-return | `frontend/src/pages/return_forecasts.js` |
| 再授权与钥匙交接 | `/key_handoffs` /key_handoffs/book-revisit，/key_handoffs/release-key，/key_handoffs/return-key | `frontend/src/pages/key_handoffs.js` |
| 白蚁实见点数复核 | `/termite_sightings` /termite_sightings/register，/termite_sightings/recount，/termite_sightings/adjudicate，/termite_sightings/status | `frontend/src/pages/termite_sightings.js` |

SQL 实体与约束在 `backend/domain` 下维护。前端使用原生 ES modules。核心算子为 对数线性滞后回归。在 log(1+实见值) 上对上次实见量和前次实际到访间隔进行线性回归。历史按日期切分，尾段留出，逆变换后报告 MAE。拒入窗口不上样，日期间隔跨过它，实见 0 保留。

只使用模拟空房观察计数和书面授权代号。系统不读取照片本体，不接入门锁。训练预测不用于现场种群诊断或防治。拒入授权挂起后，若已发出的复约授权变化，签出会阻止。

[MIT](LICENSE)
