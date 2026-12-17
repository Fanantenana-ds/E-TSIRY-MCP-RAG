CREATE TABLE IF NOT EXISTS stock (
    sku TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    alert_threshold INTEGER NOT NULL CHECK (alert_threshold >= 0),
    target_stock INTEGER NOT NULL CHECK (target_stock >= alert_threshold),
    incoming INTEGER NOT NULL CHECK (incoming >= 0),
    unit_price_ariary INTEGER NOT NULL CHECK (unit_price_ariary >= 0)
);
