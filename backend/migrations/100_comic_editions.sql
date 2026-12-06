CREATE TABLE comic_editions (
    edition_code text PRIMARY KEY,
    series_title text NOT NULL,
    volume_number integer NOT NULL CHECK (volume_number > 0),
    edition_tag text NOT NULL,
    rights_ref text NOT NULL,
    rights_until date NOT NULL,
    on_hand integer NOT NULL CHECK (on_hand >= 0),
    minimum_print integer NOT NULL CHECK (minimum_print > 0),
    pack_size integer NOT NULL CHECK (pack_size > 0),
    lead_weeks integer NOT NULL CHECK (lead_weeks BETWEEN 1 AND 12),
    UNIQUE (series_title, volume_number, edition_tag)
);

CREATE TABLE edition_outlets (
    edition_code text NOT NULL REFERENCES comic_editions(edition_code),
    outlet_code text NOT NULL,
    outlet_kind text NOT NULL CHECK (outlet_kind IN ('bookshop','convention','direct')),
    PRIMARY KEY (edition_code,outlet_code)
);
