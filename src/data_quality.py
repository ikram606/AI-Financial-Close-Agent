from src.database import get_connection


QUALITY_CHECKS = {

    "missing_payout_id": """
        SELECT COUNT(*)
        FROM source.settlement_lines
        WHERE payout_id IS NULL
    """,

    "orphan_lines": """
        SELECT COUNT(*)
        FROM source.settlement_lines s
        LEFT JOIN source.payouts p
            ON s.payout_id = p.payout_id
        WHERE s.payout_id IS NOT NULL
            AND p.payout_id IS NULL
    """,

    "repeated_reference_groups": """
        SELECT COUNT(*)
        FROM (
            SELECT processor, processor_txn_ref
            FROM source.settlement_lines
            GROUP BY processor, processor_txn_ref
            HAVING COUNT(*) > 1
        ) AS repeated_refs
    """,

    "payout_amount_mismatch": """
        SELECT COUNT(*)
        FROM (
            SELECT p.payout_id
            FROM source.payouts p
            JOIN source.settlement_lines s
                ON p.payout_id = s.payout_id
            GROUP BY p.payout_id, p.amount_minor
            HAVING p.amount_minor <> SUM(s.net_amount_minor)
        ) AS mismatches
    """,

    "currency_mismatch": """
        SELECT COUNT(*)
        FROM source.settlement_lines s
        JOIN source.payouts p
            ON s.payout_id = p.payout_id
        WHERE s.settle_currency <> p.settle_currency
    """,

    "payout_without_lines": """
        SELECT COUNT(*)
        FROM source.payouts p
        LEFT JOIN source.settlement_lines s
            ON p.payout_id = s.payout_id
        WHERE s.line_id IS NULL
    """
}
def run_quality_checks():

    results = {}

    with get_connection() as conn:
        with conn.cursor() as cursor:

            for name, query in QUALITY_CHECKS.items():

                cursor.execute(query)

                count = cursor.fetchone()[0]

                results[name] = count

    return results
if __name__ == "__main__":

    results = run_quality_checks()

    print("\n=== DATA QUALITY REPORT ===\n")

    for name, count in results.items():
        print(f"{name:30} : {count:,}")