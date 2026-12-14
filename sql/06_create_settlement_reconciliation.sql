
CREATE TABLE IF NOT EXISTS results.settlement_reconciliation (

    line_id TEXT PRIMARY KEY,

    payout_id TEXT,

    reconstructed_stmt_line_id TEXT,

    net_amount_minor BIGINT NOT NULL,

    status TEXT NOT NULL CHECK (
        status IN (
            'MATCHED',
            'INCONSISTENT',
            'UNMATCHED'
        )
    ),

    match_method TEXT CHECK (
        match_method IN (
            'DIRECT_REFERENCE',
            'SUBSET_SUM'
        )
    ),

    reason TEXT,

    reconciled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (
        NOT (
            payout_id IS NOT NULL
            AND reconstructed_stmt_line_id IS NOT NULL
        )
    ),

    CHECK (
        status <> 'MATCHED'
        OR (
            (
                payout_id IS NOT NULL
                AND match_method = 'DIRECT_REFERENCE'
            )
            OR
            (
                reconstructed_stmt_line_id IS NOT NULL
                AND match_method = 'SUBSET_SUM'
            )
        ) IS TRUE
    )
);
