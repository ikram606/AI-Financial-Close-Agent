CREATE SCHEMA IF NOT EXISTS source;
CREATE SCHEMA IF NOT EXISTS evaluation;
CREATE SCHEMA IF NOT EXISTS results;


CREATE TABLE IF NOT EXISTS source.ledger (
    txn_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    amount_minor BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    processor TEXT NOT NULL,
    processor_ref TEXT,
    customer_ref TEXT,
    original_txn_id TEXT,
    status TEXT NOT NULL
);


CREATE TABLE IF NOT EXISTS source.settlement_lines (
    line_id TEXT PRIMARY KEY,
    processor TEXT NOT NULL,
    line_type TEXT NOT NULL,
    processor_txn_ref TEXT NOT NULL,
    merchant_ref TEXT,
    entity_id TEXT NOT NULL,
    gross_currency VARCHAR(3) NOT NULL,
    gross_amount_minor BIGINT,
    fee_amount_minor BIGINT,
    net_amount_minor BIGINT NOT NULL,
    settle_currency VARCHAR(3) NOT NULL,
    fx_rate DOUBLE PRECISION,
    sales_date DATE NOT NULL,
    payout_id TEXT
);


CREATE TABLE IF NOT EXISTS source.payouts (
    payout_id TEXT PRIMARY KEY,
    payout_ref TEXT NOT NULL,
    processor TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    settle_currency VARCHAR(3) NOT NULL,
    amount_minor BIGINT NOT NULL,
    line_count BIGINT NOT NULL,
    sales_date DATE NOT NULL,
    expected_arrival_date DATE NOT NULL
);


CREATE TABLE IF NOT EXISTS source.bank_statements (
    stmt_line_id TEXT PRIMARY KEY,
    bank_account TEXT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    amount_minor BIGINT NOT NULL,
    value_date DATE NOT NULL,
    counterparty TEXT NOT NULL,
    reference TEXT NOT NULL,
    direction TEXT NOT NULL
);