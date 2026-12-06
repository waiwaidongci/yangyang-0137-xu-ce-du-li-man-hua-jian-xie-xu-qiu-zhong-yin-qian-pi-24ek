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

Worker 作业详情由录入员和复核员查看。宿主运行 API 与 worker 时，两者需共用可读写的 `/var/lib/workbench`。Compose 为该目录创建命名卷。
