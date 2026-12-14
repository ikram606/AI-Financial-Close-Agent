
from time import perf_counter

from src.database import get_connection


# ==========================================
# RULE 1: EXACT MATCHING
# ==========================================

EXACT_MATCH_QUERY = """
WITH candidates AS (
    SELECT
        p.payout_id,
        b.stmt_line_id
    FROM source.payouts p
    JOIN source.bank_statements b
        ON p.payout_ref = SUBSTRING(
            b.reference FROM
            '(?:PAY|ADL|STR)-[0-9]{8}-E[0-9]{4}-[A-Z]{3}-[a-fA-F0-9]{4}'
        )
        AND p.amount_minor = b.amount_minor
        AND p.settle_currency = b.currency
        AND p.expected_arrival_date = b.value_date
    WHERE (
        (p.amount_minor > 0 AND b.direction = 'credit')
        OR
        (p.amount_minor < 0 AND b.direction = 'debit')
    )
),
ranked_candidates AS (
    SELECT
        payout_id,
        stmt_line_id,
        COUNT(*) OVER (
            PARTITION BY payout_id
        ) AS payout_candidates,
        COUNT(*) OVER (
            PARTITION BY stmt_line_id
        ) AS bank_candidates
    FROM candidates
),
candidate_summary AS (
    SELECT
        payout_id,
        COUNT(*) AS candidate_count,
        MAX(stmt_line_id) FILTER (
            WHERE payout_candidates = 1
            AND bank_candidates = 1
        ) AS matched_stmt_line_id
    FROM ranked_candidates
    GROUP BY payout_id
)
INSERT INTO results.bank_reconciliation (
    payout_id,
    stmt_line_id,
    status,
    match_method,
    candidate_count
)
SELECT
    p.payout_id,
    c.matched_stmt_line_id,
    CASE
        WHEN c.matched_stmt_line_id IS NOT NULL
            THEN 'MATCHED'
        WHEN c.candidate_count > 0
            THEN 'AMBIGUOUS'
        ELSE 'UNMATCHED'
    END,
    CASE
        WHEN c.matched_stmt_line_id IS NOT NULL
            THEN 'EXACT'
        ELSE NULL
    END,
    COALESCE(c.candidate_count, 0)
FROM source.payouts p
LEFT JOIN candidate_summary c
    ON p.payout_id = c.payout_id;
"""


# ==========================================
# RULE 2: MATCHING WITHOUT FULL REFERENCE
# ==========================================

AMOUNT_DATE_MATCH_QUERY = """
WITH candidates AS (
    SELECT
        p.payout_id,
        b.stmt_line_id
    FROM source.payouts p
    JOIN results.bank_reconciliation r
        ON p.payout_id = r.payout_id
    JOIN source.bank_statements b
        ON p.amount_minor = b.amount_minor
        AND p.settle_currency = b.currency
        AND p.expected_arrival_date = b.value_date
        AND p.processor = LOWER(
            SPLIT_PART(b.bank_account, '-', 2)
        )
    WHERE r.status = 'UNMATCHED'
        AND (
            (p.amount_minor > 0 AND b.direction = 'credit')
            OR
            (p.amount_minor < 0 AND b.direction = 'debit')
        )
        AND SUBSTRING(
            b.reference FROM
            '(?:PAY|ADL|STR)-[0-9]{8}-E[0-9]{4}-[A-Z]{3}-[a-fA-F0-9]{4}'
        ) IS NULL
        AND NOT EXISTS (
            SELECT 1
            FROM results.bank_reconciliation used
            WHERE used.stmt_line_id = b.stmt_line_id
        )
),
ranked_candidates AS (
    SELECT
        *,
        COUNT(*) OVER (
            PARTITION BY payout_id
        ) AS payout_candidates,
        COUNT(*) OVER (
            PARTITION BY stmt_line_id
        ) AS bank_candidates
    FROM candidates
),
candidate_summary AS (
    SELECT
        payout_id,
        COUNT(*) AS candidate_count,
        MAX(stmt_line_id) FILTER (
            WHERE payout_candidates = 1
            AND bank_candidates = 1
        ) AS matched_stmt_line_id
    FROM ranked_candidates
    GROUP BY payout_id
)
UPDATE results.bank_reconciliation r
SET
    stmt_line_id = c.matched_stmt_line_id,
    status = CASE
        WHEN c.matched_stmt_line_id IS NOT NULL
            THEN 'MATCHED'
        ELSE 'AMBIGUOUS'
    END,
    match_method = CASE
        WHEN c.matched_stmt_line_id IS NOT NULL
            THEN 'AMOUNT_DATE_PROCESSOR'
        ELSE NULL
    END,
    candidate_count = c.candidate_count,
    reconciled_at = NOW()
FROM candidate_summary c
WHERE r.payout_id = c.payout_id
    AND r.status = 'UNMATCHED';
"""


# ==========================================
# RECONCILIATION PIPELINE
# ==========================================

def run_reconciliation():

    total_start = perf_counter()

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                TRUNCATE TABLE results.bank_reconciliation
            """)

            # Rule 1: Exact matching

            print(
                "Running EXACT matching...",
                flush=True
            )

            start = perf_counter()

            cursor.execute(EXACT_MATCH_QUERY)

            print(
                f"EXACT completed in "
                f"{perf_counter() - start:.2f}s",
                flush=True
            )

            # Refresh PostgreSQL statistics

            print(
                "Refreshing PostgreSQL statistics...",
                flush=True
            )

            cursor.execute("""
                ANALYZE results.bank_reconciliation
            """)

            # Rule 2: Matching without full reference

            print(
                "Running AMOUNT_DATE_PROCESSOR matching...",
                flush=True
            )

            start = perf_counter()

            cursor.execute(AMOUNT_DATE_MATCH_QUERY)

            print(
                f"AMOUNT_DATE_PROCESSOR completed in "
                f"{perf_counter() - start:.2f}s",
                flush=True
            )

            # Retrieve reconciliation results

            cursor.execute("""
                SELECT
                    status,
                    match_method,
                    COUNT(*)
                FROM results.bank_reconciliation
                GROUP BY status, match_method
                ORDER BY status, match_method
            """)

            results = cursor.fetchall()

    print(
        f"Bank reconciliation completed in "
        f"{perf_counter() - total_start:.2f}s",
        flush=True
    )

    return results


# ==========================================
# MAIN
# ==========================================

if __name__ == "__main__":

    results = run_reconciliation()

    print("\n=== BANK RECONCILIATION REPORT ===\n")

    for status, method, count in results:

        print(
            f"{status:12} | "
            f"{method or '-':25} | "
            f"{count:,}"
        )
