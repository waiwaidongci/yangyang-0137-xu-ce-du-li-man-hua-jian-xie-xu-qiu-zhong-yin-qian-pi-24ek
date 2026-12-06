CREATE TABLE print_forecasts (
    forecast_code uuid PRIMARY KEY,
    edition_code text NOT NULL REFERENCES comic_editions(edition_code),
    start_week date NOT NULL,
    end_week date NOT NULL CHECK (end_week > start_week),
    coverage_weeks integer NOT NULL CHECK (coverage_weeks BETWEEN 1 AND 16),
    job_id uuid UNIQUE NOT NULL REFERENCES worker_jobs(id),
    submitted_by bigint NOT NULL REFERENCES app_users(id),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','ready','ordered')),
    result jsonb
);

CREATE INDEX print_forecast_issue ON print_forecasts (edition_code, status);
