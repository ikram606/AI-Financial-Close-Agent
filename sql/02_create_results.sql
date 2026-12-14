CREATE TABLE IF NOT EXISTS results.bank_reconciliation (
    payout_id TEXT PRIMARY KEY,

    stmt_line_id TEXT UNIQUE,

    status TEXT NOT NULL
        CHECK (
            status IN (
                'MATCHED',
                'AMBIGUOUS',
                'UNMATCHED'
            )
        ),

    match_method TEXT,

    candidate_count INTEGER NOT NULL DEFAULT 0,

    reconciled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (
        (status = 'MATCHED' AND stmt_line_id IS NOT NULL)
        OR
        (status <> 'MATCHED' AND stmt_line_id IS NULL)
    )
);