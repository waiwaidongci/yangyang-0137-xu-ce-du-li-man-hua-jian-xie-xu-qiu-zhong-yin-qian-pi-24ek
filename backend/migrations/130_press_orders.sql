CREATE TABLE press_orders (
    purchase_code text PRIMARY KEY,
    forecast_code uuid UNIQUE NOT NULL REFERENCES print_forecasts(forecast_code),
    press_day date NOT NULL,
    expected_delivery date NOT NULL CHECK (expected_delivery > press_day),
    copies integer NOT NULL CHECK (copies > 0),
    rights_ref text NOT NULL,
    proof_ref text NOT NULL,
    signed_by bigint NOT NULL REFERENCES app_users(id),
    signed_at timestamptz NOT NULL DEFAULT now()
);
