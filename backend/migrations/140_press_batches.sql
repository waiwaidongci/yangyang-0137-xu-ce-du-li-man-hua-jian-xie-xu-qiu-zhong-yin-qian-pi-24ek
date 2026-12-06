-- 每周（周一）印厂只接一卷重印：一个周批次对应一张已签发的采购单。
-- purchase_code 即原单编号，重试原单时凭它幂等取回，不新增批次；
-- week_start 唯一约束在数据库层保证同周只签一个批次，配合签批事务内的
-- pg_advisory_xact_lock 串行化两位编辑的并发提交。
CREATE TABLE press_batches (
    purchase_code text PRIMARY KEY REFERENCES press_orders(purchase_code),
    week_start date NOT NULL UNIQUE,
    forecast_code uuid NOT NULL UNIQUE REFERENCES print_forecasts(forecast_code),
    edition_code text NOT NULL REFERENCES comic_editions(edition_code),
    decision jsonb NOT NULL,
    signed_by bigint NOT NULL REFERENCES app_users(id),
    signed_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX press_batches_week ON press_batches (week_start DESC);
