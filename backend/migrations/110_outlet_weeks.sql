CREATE TABLE outlet_weeks (
    edition_code text NOT NULL,
    outlet_code text NOT NULL,
    week_start date NOT NULL CHECK (extract(isodow FROM week_start)=1),
    disposition text NOT NULL CHECK (disposition IN ('complete','stockout')),
    sold integer NOT NULL CHECK (sold >= 0),
    PRIMARY KEY (edition_code,outlet_code,week_start),
    FOREIGN KEY (edition_code,outlet_code) REFERENCES edition_outlets(edition_code,outlet_code)
);
