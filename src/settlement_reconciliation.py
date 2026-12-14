
from src.database import get_connection


RECONCILIATION_QUERY = """
WITH payout_totals AS (
    SELECT
        payout_id,
        SUM(net_amount_minor) AS total_amount,
        COUNT(*) AS total_lines
    FROM source.settlement_lines
    WHERE payout_id IS NOT NULL
    GROUP BY payout_id
),

classified AS (
    SELECT
        s.line_id,
        s.payout_id,
        r.stmt_line_id AS reconstructed_stmt_line_id,
        s.net_amount_minor,

        CASE

            WHEN s.payout_id IS NOT NULL
                AND p.payout_id IS NULL
                THEN 'PAYOUT_NOT_FOUND'

            WHEN s.payout_id IS NOT NULL
                AND s.processor <> p.processor
                THEN 'PROCESSOR_MISMATCH'

            WHEN s.payout_id IS NOT NULL
                AND s.entity_id <> p.entity_id
                THEN 'ENTITY_MISMATCH'

            WHEN s.payout_id IS NOT NULL
                AND s.settle_currency <> p.settle_currency
                THEN 'CURRENCY_MISMATCH'

            WHEN s.payout_id IS NOT NULL
                AND t.total_amount <> p.amount_minor
                THEN 'PAYOUT_AMOUNT_MISMATCH'

            WHEN s.payout_id IS NOT NULL
                AND t.total_lines <> p.line_count
                THEN 'PAYOUT_LINE_COUNT_MISMATCH'

            WHEN s.payout_id IS NULL
                AND r.line_id IS NULL
                THEN 'NO_PAYOUT_ASSOCIATION'

            ELSE NULL

        END AS reason

    FROM source.settlement_lines s

    LEFT JOIN source.payouts p
        ON s.payout_id = p.payout_id

    LEFT JOIN payout_totals t
        ON s.payout_id = t.payout_id

    LEFT JOIN results.reconstructed_payout_lines r
        ON s.line_id = r.line_id
        AND s.payout_id IS NULL
)

INSERT INTO results.settlement_reconciliation (
    line_id,
    payout_id,
    reconstructed_stmt_line_id,
    net_amount_minor,
    status,
    match_method,
    reason
)

SELECT
    line_id,
    payout_id,
    reconstructed_stmt_line_id,
    net_amount_minor,

    CASE

        WHEN reason = 'NO_PAYOUT_ASSOCIATION'
            THEN 'UNMATCHED'

        WHEN reason IS NOT NULL
            THEN 'INCONSISTENT'

        ELSE 'MATCHED'

    END,

    CASE

        WHEN payout_id IS NOT NULL
            THEN 'DIRECT_REFERENCE'

        WHEN reconstructed_stmt_line_id IS NOT NULL
            THEN 'SUBSET_SUM'

        ELSE NULL

    END,

    reason

FROM classified;
"""


REPORT_QUERY = """
SELECT
    status,
    match_method,
    reason,
    COUNT(*) AS total
FROM results.settlement_reconciliation
GROUP BY status, match_method, reason
ORDER BY status, match_method, reason;
"""


def run_settlement_reconciliation():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                TRUNCATE TABLE
                    results.settlement_reconciliation
            """)

            cursor.execute(RECONCILIATION_QUERY)

            cursor.execute(REPORT_QUERY)

            results = cursor.fetchall()

    return results


if __name__ == "__main__":

    results = run_settlement_reconciliation()

    print("\n=== SETTLEMENT RECONCILIATION REPORT ===\n")

    for status, method, reason, count in results:

        print(
            f"{status:15} | "
            f"{method or '-':20} | "
            f"{reason or '-':30} | "
            f"{count:,}"
        )

    total = sum(row[3] for row in results)

    print(f"\nTotal settlement lines: {total:,}")
