
from itertools import combinations
from collections import defaultdict

from src.database import get_connection


CANDIDATES_QUERY = """
SELECT
    b.stmt_line_id,
    LOWER(SPLIT_PART(b.bank_account, '-', 2)) AS processor,
    SUBSTRING(b.reference FROM 'E[0-9]{4}') AS entity_id,
    b.currency,
    b.amount_minor,
    b.value_date,
    s.line_id,
    s.net_amount_minor
FROM source.bank_statements b
LEFT JOIN source.settlement_lines s
    ON s.processor = LOWER(
        SPLIT_PART(b.bank_account, '-', 2)
    )
    AND s.entity_id = SUBSTRING(
        b.reference FROM 'E[0-9]{4}'
    )
    AND s.settle_currency = b.currency
    AND s.payout_id IS NULL
    AND (
        (
            s.processor IN ('adler', 'paypilot')
            AND b.value_date - s.sales_date BETWEEN 1 AND 3
        )
        OR
        (
            s.processor = 'stratus'
            AND b.value_date - s.sales_date BETWEEN 2 AND 4
        )
    )
WHERE b.reference LIKE '% SETTLEMENT %'
    AND SUBSTRING(b.reference FROM 'E[0-9]{4}') IS NOT NULL
    AND NOT EXISTS (
        SELECT 1
        FROM results.bank_reconciliation r
        WHERE r.stmt_line_id = b.stmt_line_id
    )
ORDER BY b.stmt_line_id, s.line_id;
"""


def load_candidates(cursor):

    cursor.execute(CANDIDATES_QUERY)

    operations = {}

    for row in cursor.fetchall():

        (
            stmt_line_id,
            processor,
            entity_id,
            currency,
            amount,
            value_date,
            line_id,
            net_amount
        ) = row

        if stmt_line_id not in operations:

            operations[stmt_line_id] = {
                "stmt_line_id": stmt_line_id,
                "processor": processor,
                "entity_id": entity_id,
                "currency": currency,
                "amount_minor": amount,
                "value_date": value_date,
                "candidates": []
            }

        if line_id is not None:

            operations[stmt_line_id]["candidates"].append(
                (line_id, net_amount)
            )

    return operations


def find_combinations(candidates, target):

    solutions = []

    for size in range(1, len(candidates) + 1):

        for subset in combinations(candidates, size):

            total = sum(amount for _, amount in subset)

            if total == target:

                solutions.append(subset)

    return solutions


def reconstruct_operations(operations):

    results = {}

    for stmt_id, operation in operations.items():

        candidates = operation["candidates"]

        solutions = find_combinations(
            candidates,
            operation["amount_minor"]
        )

        if len(solutions) == 1:
            status = "MATCHED"

        elif len(solutions) > 1:
            status = "AMBIGUOUS"

        else:
            status = "UNMATCHED"

        results[stmt_id] = {
            **operation,
            "status": status,
            "candidate_count": len(candidates),
            "solution_count": len(solutions),
            "solutions": solutions
        }

    return results


def resolve_conflicts(results):

    line_usage = defaultdict(set)

    for stmt_id, result in results.items():

        for solution in result["solutions"]:

            for line_id, _ in solution:

                line_usage[line_id].add(stmt_id)

    conflicting_operations = set()

    for stmt_ids in line_usage.values():

        if len(stmt_ids) > 1:

            conflicting_operations.update(stmt_ids)

    for stmt_id in conflicting_operations:

        results[stmt_id]["status"] = "AMBIGUOUS"

    return results


def save_results(cursor, results):

    cursor.execute("""
        TRUNCATE TABLE
            results.reconstructed_payout_lines,
            results.reconstructed_payouts
    """)

    payout_rows = []
    line_rows = []

    for stmt_id, result in results.items():

        payout_rows.append((
            stmt_id,
            result["processor"],
            result["entity_id"],
            result["currency"],
            result["amount_minor"],
            result["value_date"],
            result["status"],
            result["candidate_count"],
            result["solution_count"]
        ))

        if result["status"] == "MATCHED":

            solution = result["solutions"][0]

            for line_id, amount in solution:

                line_rows.append((
                    line_id,
                    stmt_id,
                    amount
                ))

    cursor.executemany("""
        INSERT INTO results.reconstructed_payouts (
            stmt_line_id,
            processor,
            entity_id,
            currency,
            amount_minor,
            value_date,
            status,
            candidate_count,
            solution_count
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, payout_rows)

    cursor.executemany("""
        INSERT INTO results.reconstructed_payout_lines (
            line_id,
            stmt_line_id,
            net_amount_minor
        )
        VALUES (%s, %s, %s)
    """, line_rows)


def run_reconstruction():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            operations = load_candidates(cursor)

            results = reconstruct_operations(operations)

            results = resolve_conflicts(results)

            save_results(cursor, results)

    return results


if __name__ == "__main__":

    results = run_reconstruction()

    print("\n=== PAYOUT RECONSTRUCTION REPORT ===\n")

    print(f"Total operations : {len(results):,}")

    for status in ["MATCHED", "AMBIGUOUS", "UNMATCHED"]:

        count = sum(
            result["status"] == status
            for result in results.values()
        )

        print(f"{status:17}: {count:,}")

    total_lines = sum(
        len(result["solutions"][0])
        for result in results.values()
        if result["status"] == "MATCHED"
    )

    print(f"\nReconstructed settlement lines: {total_lines:,}")
