# 续册 · 独立漫画间歇需求与重印签批

苔城漫画社由一位责任编辑、两位运营和一家合作印厂维持 6 个连载卷册。过去在书店周表与自营后台合计销量，用均值猜下一次印量，再人工对照授权合同。缺报被当成零销量，展会后缺货周压低估算，合同截止日与印厂预计交货日有时不一致。系统核对渠道周记和销售窗口，对完整周估算需求，生成有印次版权绑定的重印签批。上游提供卷号、分渠道周记和版权编号，下游可读打样版本与交货单。

## 启动

```sh
cp .env.example .env
docker compose up --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

Swagger 在[网关 /docs](http://localhost:18526/docs)与[后端 /docs](http://localhost:19526/docs)。PostgreSQL 的调试端口为 18026。Compose 提供 Nginx API 代理、FastAPI 服务、Python 预测 worker、PostgreSQL 和 Redis。Croston-SBA 直接用 Python 浮点递推。

本地开发可通过 `docker compose up -d db redis` 启动数据库和缓存依赖。在 `backend` 安装 `requirements.txt`，设置 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`，运行 `uvicorn app:app --reload` 与 `python -m worker`。环境变量及端口见 `.env.example`，`SEED_DEMO` 控制启动演示数据。`backend/domain` 保存分渠道账期、测算、出单与路由，`backend/migrations` 保存实体和约束。许可证见 `LICENSE`。

## 权限

统一演示密码 `Demo-Repair-2026`。经 `POST /api/auth/login` 登录，随后发送 Bearer JWT。

| 角色 | 邮箱 | 可做事项 |
|---|---|---|
| 运营 | operator@demo.local | 填写渠道销售周记，补报缺漏，发起预测 |
| 责任编辑 | reviewer@demo.local | 管理印次渠道，核实试算和版权，签发印厂批次 |
| 印厂读者 | viewer@demo.local | 查印次和已签发交货单，查看打样编号 |

角色枚举见 `foundation/auth.py` 和 `migrations/000_foundation.sql`。渠道类型、销售周记状态见 `domain/publication_forms.py`、`migrations/100_comic_editions.sql` 和 `migrations/110_outlet_weeks.sql`。预测状态见 `migrations/120_print_forecasts.sql`、`domain/forecast_register.py`、`domain/forecast_compute.py`、`domain/press_register.py`。

## 演示工作剧本

1. 10 月 30 日 08:45，运营查看《苔城夜班》第二册首印 `MOSS-V2-R1` 的两个渠道。
2. 09:00，运营提交 8 月 10 日至 10 月 26 日的 12 周窗口。自营邮购在 10 月 26 日缺报，测算被退回。
3. 09:10，向自营确认后补记 10 月 26 日为完整周且售出 4 册。
4. 09:15，报告剔除 8 月 31 日和 10 月 19 日两个断货周，用剩余 10 周做间歇预测，得到约 4.32 册／有效周。
5. 09:20，3 周印刷交期加 8 周供货覆盖，可售 4 册，短缺 44 册。按开机至少 25 册、每包 5 册，建议 45 册。
6. 09:30，编辑尝试记录 2027 年 3 月 22 日开机。交货越过 3 月 31 日授权期限，签批被拒。
7. 09:40，编辑核对版权编号 `RIGHTS-D02` 与打样编号 `PROOF-V2A`，确认 11 月 2 日开机并签发 `PRESS-B14`。
8. 10:00，印厂查询签批批次，获得 45 册和 11 月 23 日交货日期。

周记先核对每周每渠道齐全。只要一个渠道断货，就把该周从有效暴露时钟中剔除。保留真实的零销量周。对每个正需求周，以 0.2 指数平滑销量和正需求周间距，再用 `(1−α/2)×销量水平÷间距` 修正 Croston 的偏差。至少需要 6 周完整数据和 3 个正需求周。测算和签批保留独立记录，同一或更旧窗口的再次签批会被拒绝。库存可售册数是印次登记时的输入，样例用于单次重印决策。

## 每周一批与跨卷仲裁

印厂每周一只接一卷重印。签批不再只看被提交的那一卷，而是在签批事务内汇总本周所有 `ready` 且未签单的测算卷（迁移 `140_press_batches.sql` 增加 `press_batches`，`week_start` 唯一、`purchase_code` 即原单编号）：

- 晚一周缺册增量：按 `weekly_rate ×（交期 + 覆盖周 + 1）` 与 `weekly_rate ×（交期 + 覆盖周）` 分别取整需求，对照 `on_hand` 求短缺之差 `delay_extra_shortage`。
- 本周交货 `开机日 + lead_weeks×7` 晚于 `rights_until` 的卷直接不排（`excluded_rights`，原有签批校验同样拒绝）。
- 可印卷按缺册增量降序中签；增量相同时“只剩本周可印”（本周交货在授权内、顺延一周即超期）优先，再按卷号稳定排序。
- 决策单 `decision`（随批次持久化并在签批响应中返回）逐卷写明指标、排名与处置：`selected`、`deferred_next_week`（可顺延）、`blocked_rights`（错过本周即越过版权期限，不再排）、`excluded_rights`。

接口（均在 `/api` 下，签批类需 `reviewer`）：

| 方法与路径 | 说明 |
|---|---|
| `GET /press-batches/plan?week_start=2026-12-07` | 返回本周仲裁决策单：每卷晚一周缺册增量、两个交货日、版权窗口、排名、中签卷与各卷去向 |
| `POST /forecasts/{forecast_code}/press-order` | 原签批入口；现按周仲裁门禁签发：提交卷不是本周中签卷时返回 409 并附完整决策单；同周已有批次返回 409 |
| `POST /press-batches` | 周批次签批，请求体同 `PrintAuthorization`（可带 `forecast_code`）；省略 `forecast_code` 时由接口直接挑中签卷，印量仍须满足补短、起印数与整包 |
| `GET /press-batches?week_start=` / `GET /press-batches/{purchase_code}` | 查询已签周批次及其决策单（任意登录角色） |

并发与重试：同周签批在事务内取 `pg_advisory_xact_lock`（按周一日期）串行化，叠加 `press_batches.week_start` 唯一约束，两位编辑同时提交也只落一个批次；同一 `purchase_code` 的原单重试直接回原批次（HTTP 200、`replayed=true`），不新增订单或批次，同单号改挂另一测算则返回 409。

Worker 作业详情由录入员和复核员查看。宿主运行 API 与 worker 时，两者需共用可读写的 `/var/lib/workbench`。Compose 为该目录创建命名卷。
