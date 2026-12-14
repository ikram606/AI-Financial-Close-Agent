CREATE TABLE IF NOT EXISTS results.ledger_reconciliation (

    txn_id TEXT PRIMARY KEY,

    status TEXT NOT NULL
        CHECK (
            status IN (
                'MATCHED',
                'AMBIGUOUS',
                'UNMATCHED'
            )
        ),

    match_method TEXT
        CHECK (
            match_method IN (
                'PROCESSOR_REFERENCE',
                'MERCHANT_REFERENCE',
                'ONE_TO_MANY',
                'AMOUNT_DATE'
            )
        ),

    candidate_count INTEGER NOT NULL DEFAULT 0
        CHECK (candidate_count >= 0),

    reason TEXT,

    reconciled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (
        (status = 'MATCHED' AND match_method IS NOT NULL)
        OR
        (status <> 'MATCHED' AND match_method IS NULL)
    )
);


CREATE TABLE IF NOT EXISTS results.ledger_reconciliation_lines (

    line_id TEXT PRIMARY KEY,

    txn_id TEXT NOT NULL
        REFERENCES results.ledger_reconciliation(txn_id)
        ON DELETE CASCADE,

    net_amount_minor BIGINT NOT NULL
);


CREATE INDEX IF NOT EXISTS idx_ledger_result_lines_txn
ON results.ledger_reconciliation_lines(txn_id);
CREATE INDEX IF NOT EXISTS idx_ledger_processor_ref
ON source.ledger(processor, processor_ref);


CREATE INDEX IF NOT EXISTS idx_settlement_processor_ref
ON source.settlement_lines(processor, processor_txn_ref);


CREATE INDEX IF NOT EXISTS idx_ledger_order
ON source.ledger(processor, entity_id, order_id);


CREATE INDEX IF NOT EXISTS idx_settlement_merchant
ON source.settlement_lines(
    processor,
    entity_id,
    merchant_ref
);


CREATE INDEX IF NOT EXISTS idx_settlement_amount_date
ON source.settlement_lines(
    processor,
    entity_id,
    gross_currency,
    gross_amount_minor,
    sales_date
);