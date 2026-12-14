CREATE INDEX IF NOT EXISTS idx_bank_amount_currency_date
ON source.bank_statements (
    amount_minor,
    currency,
    value_date
);

ANALYZE source.bank_statements;
ANALYZE source.payouts;