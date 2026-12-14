
CREATE TABLE IF NOT EXISTS results.reconstructed_payouts (
    stmt_line_id TEXT PRIMARY KEY,
    processor TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    amount_minor BIGINT NOT NULL,
    value_date DATE NOT NULL,

    status TEXT NOT NULL CHECK (
        status IN (
            'MATCHED',
            'AMBIGUOUS',
            'UNMATCHED'
        )
    ),

    candidate_count INTEGER NOT NULL DEFAULT 0
        CHECK (candidate_count >= 0),

    solution_count INTEGER NOT NULL DEFAULT 0
        CHECK (solution_count >= 0),

    reconstructed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


CREATE TABLE IF NOT EXISTS results.reconstructed_payout_lines (
    line_id TEXT PRIMARY KEY,

    stmt_line_id TEXT NOT NULL REFERENCES
        results.reconstructed_payouts(stmt_line_id)
        ON DELETE CASCADE,

    net_amount_minor BIGINT NOT NULL
);
