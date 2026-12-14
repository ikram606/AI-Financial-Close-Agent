CREATE SCHEMA IF NOT EXISTS evaluation;

CREATE TABLE IF NOT EXISTS evaluation.truth_payout_bank (
    payout_id TEXT NOT NULL,
    stmt_line_id TEXT NOT NULL,
    PRIMARY KEY (payout_id, stmt_line_id)
);

CREATE TABLE IF NOT EXISTS evaluation.labels_payout (
    payout_id TEXT PRIMARY KEY,
    level TEXT NOT NULL,
    is_matchable BOOLEAN NOT NULL,
    member_count BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS evaluation.labels_bank (
    stmt_line_id TEXT PRIMARY KEY,
    match_type TEXT NOT NULL,
    is_matchable BOOLEAN NOT NULL
);