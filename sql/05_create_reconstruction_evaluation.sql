CREATE TABLE IF NOT EXISTS evaluation.truth_line_payout (
    line_id TEXT NOT NULL,
    payout_id TEXT NOT NULL,
    PRIMARY KEY (line_id, payout_id)
);