
from time import perf_counter

from src.database import get_connection


# ==========================================================
# 1. CONDITIONS COMMUNES DE RAPPROCHEMENT
# ==========================================================

COMMON_CONDITIONS = """
    l.processor = s.processor

    AND l.entity_id = s.entity_id

    AND l.currency = s.gross_currency

    AND s.sales_date BETWEEN
        (l.created_at AT TIME ZONE 'UTC')::date - 1
        AND
        (l.created_at AT TIME ZONE 'UTC')::date + 1

    AND (
        (l.type = 'charge' AND s.line_type = 'capture')

        OR

        (l.type = 'refund' AND s.line_type = 'refund')

        OR

        (l.type = 'dispute' AND s.line_type = 'chargeback')
    )
"""


AMOUNT_CONDITION = """
    (
        l.amount_minor = s.gross_amount_minor

        OR s.gross_amount_minor IS NULL
    )
"""


INITIALIZE_QUERY = """
    INSERT INTO results.ledger_reconciliation (
        txn_id,
        status,
        candidate_count,
        reason
    )

    SELECT
        txn_id,
        'UNMATCHED',
        0,
        'NO_MATCH_FOUND'

    FROM source.ledger;
"""


# ==========================================================
# 2. VALIDATION DES CANDIDATS ONE-TO-ONE
# ==========================================================

def save_one_to_one_candidates(cursor, method):

    cursor.execute("ANALYZE match_candidates;")

    cursor.execute("""
        CREATE TEMP TABLE ranked_candidates
        ON COMMIT DROP AS

        SELECT
            *,

            COUNT(*) OVER (
                PARTITION BY txn_id
            ) AS txn_candidates,

            COUNT(*) OVER (
                PARTITION BY line_id
            ) AS line_candidates

        FROM match_candidates;
    """)

    cursor.execute("ANALYZE ranked_candidates;")

    # Identifier les correspondances ambiguës

    cursor.execute("""
        UPDATE results.ledger_reconciliation r

        SET
            status = 'AMBIGUOUS',
            candidate_count = c.total,
            reason = 'MULTIPLE_CANDIDATES'

        FROM (
            SELECT
                txn_id,
                COUNT(*) AS total

            FROM ranked_candidates

            GROUP BY txn_id

            HAVING COUNT(*) > 1
                OR MAX(line_candidates) > 1

        ) c

        WHERE r.txn_id = c.txn_id;
    """)

    # Enregistrer uniquement les associations uniques

    cursor.execute("""
        INSERT INTO results.ledger_reconciliation_lines (
            line_id,
            txn_id,
            net_amount_minor
        )

        SELECT
            line_id,
            txn_id,
            net_amount_minor

        FROM ranked_candidates

        WHERE txn_candidates = 1
        AND line_candidates = 1;
    """)

    matched_count = cursor.rowcount

    cursor.execute("""
        UPDATE results.ledger_reconciliation r

        SET
            status = 'MATCHED',
            match_method = %s,
            candidate_count = 1,
            reason = NULL

        FROM ranked_candidates c

        WHERE r.txn_id = c.txn_id

        AND c.txn_candidates = 1
        AND c.line_candidates = 1;

    """, (method,))

    cursor.execute("DROP TABLE ranked_candidates;")
    cursor.execute("DROP TABLE match_candidates;")

    return matched_count


# ==========================================================
# 3. MOTEUR GENERIQUE ONE-TO-ONE
# ==========================================================

def match_one_to_one(cursor, condition, method):

    start = perf_counter()

    print(f"Starting {method}...", flush=True)

    cursor.execute(
        "ANALYZE results.ledger_reconciliation;"
    )

    cursor.execute(
        "ANALYZE results.ledger_reconciliation_lines;"
    )

    cursor.execute(f"""
        CREATE TEMP TABLE match_candidates
        ON COMMIT DROP AS

        SELECT
            l.txn_id,
            s.line_id,
            s.net_amount_minor

        FROM source.ledger l

        JOIN results.ledger_reconciliation r
            ON l.txn_id = r.txn_id

        JOIN source.settlement_lines s
            ON {COMMON_CONDITIONS}
            AND ({condition})

        WHERE r.status <> 'MATCHED'

        AND NOT EXISTS (
            SELECT 1

            FROM results.ledger_reconciliation_lines rl

            WHERE rl.line_id = s.line_id
        );
    """)

    matched_count = save_one_to_one_candidates(
        cursor,
        method
    )

    elapsed = perf_counter() - start

    print(
        f"{method}: {matched_count:,} matched "
        f"({elapsed:.2f} seconds)",
        flush=True
    )


# ==========================================================
# 4. RAPPROCHEMENT PAR REFERENCE PRESTATAIRE
# ==========================================================

def match_processor_reference(cursor):

    condition = f"""
        l.processor_ref = s.processor_txn_ref

        AND l.processor_ref IS NOT NULL

        AND {AMOUNT_CONDITION}
    """

    match_one_to_one(
        cursor,
        condition,
        "PROCESSOR_REFERENCE"
    )


# ==========================================================
# 5. RAPPROCHEMENT PAR REFERENCE COMMANDE
# ==========================================================

def match_merchant_reference(cursor):

    condition = f"""
        l.order_id = s.merchant_ref

        AND (
            l.processor_ref IS NULL

            OR s.processor_txn_ref IS NULL

            OR l.processor_ref = s.processor_txn_ref
        )

        AND {AMOUNT_CONDITION}
    """

    match_one_to_one(
        cursor,
        condition,
        "MERCHANT_REFERENCE"
    )


# ==========================================================
# 6. RAPPROCHEMENT ONE-TO-MANY
# ==========================================================

def match_one_to_many(cursor):

    start = perf_counter()

    print("Starting ONE_TO_MANY...", flush=True)

    cursor.execute(
        "ANALYZE results.ledger_reconciliation;"
    )

    cursor.execute(
        "ANALYZE results.ledger_reconciliation_lines;"
    )

    cursor.execute(f"""
        CREATE TEMP TABLE group_candidates
        ON COMMIT DROP AS

        SELECT
            l.txn_id,
            s.line_id,
            l.amount_minor,
            s.gross_amount_minor,
            s.net_amount_minor

        FROM source.ledger l

        JOIN results.ledger_reconciliation r
            ON l.txn_id = r.txn_id

        JOIN source.settlement_lines s
            ON {COMMON_CONDITIONS}

            AND l.order_id = s.merchant_ref

            AND (
                l.processor_ref IS NULL

                OR l.processor_ref =
                    REGEXP_REPLACE(
                        s.processor_txn_ref,
                        '-[0-9]+$',
                        ''
                    )
            )

        WHERE r.status <> 'MATCHED'

        AND NOT EXISTS (
            SELECT 1

            FROM results.ledger_reconciliation_lines rl

            WHERE rl.line_id = s.line_id
        );
    """)

    cursor.execute("ANALYZE group_candidates;")

    # Identifier les groupes financièrement cohérents

    cursor.execute("""
        CREATE TEMP TABLE valid_groups
        ON COMMIT DROP AS

        SELECT
            txn_id,
            COUNT(*) AS member_count

        FROM group_candidates

        GROUP BY txn_id, amount_minor

        HAVING COUNT(*) > 1

        AND COUNT(gross_amount_minor) = COUNT(*)

        AND SUM(gross_amount_minor) = amount_minor;
    """)

    # Identifier les lignes revendiquées par plusieurs transactions

    cursor.execute("""
        CREATE TEMP TABLE conflicting_lines
        ON COMMIT DROP AS

        SELECT line_id

        FROM group_candidates

        GROUP BY line_id

        HAVING COUNT(DISTINCT txn_id) > 1;
    """)

    # Exclure les groupes présentant des conflits

    cursor.execute("""
        DELETE FROM valid_groups v

        WHERE EXISTS (
            SELECT 1

            FROM group_candidates c

            JOIN conflicting_lines f
                ON c.line_id = f.line_id

            WHERE c.txn_id = v.txn_id
        );
    """)

    # Enregistrer les lignes des groupes valides

    cursor.execute("""
        INSERT INTO results.ledger_reconciliation_lines (
            line_id,
            txn_id,
            net_amount_minor
        )

        SELECT
            c.line_id,
            c.txn_id,
            c.net_amount_minor

        FROM group_candidates c

        JOIN valid_groups v
            ON c.txn_id = v.txn_id;
    """)

    cursor.execute("""
        UPDATE results.ledger_reconciliation r

        SET
            status = 'MATCHED',
            match_method = 'ONE_TO_MANY',
            candidate_count = v.member_count,
            reason = NULL

        FROM valid_groups v

        WHERE r.txn_id = v.txn_id;
    """)

    matched_count = cursor.rowcount

    cursor.execute("DROP TABLE conflicting_lines;")
    cursor.execute("DROP TABLE valid_groups;")
    cursor.execute("DROP TABLE group_candidates;")

    elapsed = perf_counter() - start

    print(
        f"ONE_TO_MANY: {matched_count:,} matched "
        f"({elapsed:.2f} seconds)",
        flush=True
    )


# ==========================================================
# 7. RAPPROCHEMENT AMOUNT_DATE OPTIMISE
# ==========================================================

def match_amount_date(cursor):

    start = perf_counter()

    print("Starting AMOUNT_DATE...", flush=True)

    cursor.execute(
        "ANALYZE results.ledger_reconciliation;"
    )

    cursor.execute(
        "ANALYZE results.ledger_reconciliation_lines;"
    )

    # Isoler les transactions non rapprochées

    cursor.execute("""
        CREATE TEMP TABLE remaining_ledger
        ON COMMIT DROP AS

        SELECT l.*

        FROM source.ledger l

        JOIN results.ledger_reconciliation r
            ON l.txn_id = r.txn_id

        WHERE r.status <> 'MATCHED';
    """)

    ledger_count = cursor.rowcount

    # Isoler les lignes Settlement encore disponibles

    cursor.execute("""
        CREATE TEMP TABLE remaining_settlement
        ON COMMIT DROP AS

        SELECT s.*

        FROM source.settlement_lines s

        WHERE s.gross_amount_minor IS NOT NULL

        AND NOT EXISTS (
            SELECT 1

            FROM results.ledger_reconciliation_lines rl

            WHERE rl.line_id = s.line_id
        );
    """)

    settlement_count = cursor.rowcount

    print(
        f"Remaining ledger: {ledger_count:,}",
        flush=True
    )

    print(
        f"Remaining settlement: {settlement_count:,}",
        flush=True
    )

    # Index temporaire pour accélérer la jointure

    cursor.execute("""
        CREATE INDEX idx_remaining_settlement_match

        ON remaining_settlement (
            processor,
            entity_id,
            gross_currency,
            gross_amount_minor,
            sales_date
        );
    """)

    cursor.execute("ANALYZE remaining_ledger;")
    cursor.execute("ANALYZE remaining_settlement;")

    # Rechercher les candidats sur les tables réduites

    cursor.execute(f"""
        CREATE TEMP TABLE match_candidates
        ON COMMIT DROP AS

        SELECT
            l.txn_id,
            s.line_id,
            s.net_amount_minor

        FROM remaining_ledger l

        JOIN remaining_settlement s
            ON {COMMON_CONDITIONS}

            AND l.amount_minor = s.gross_amount_minor

            AND (
                l.processor_ref IS NULL

                OR s.processor_txn_ref IS NULL
            )

            AND (
                s.merchant_ref IS NULL

                OR l.order_id = s.merchant_ref
            );
    """)

    print(
        f"AMOUNT_DATE candidates: {cursor.rowcount:,}",
        flush=True
    )

    matched_count = save_one_to_one_candidates(
        cursor,
        "AMOUNT_DATE"
    )

    cursor.execute("DROP TABLE remaining_settlement;")
    cursor.execute("DROP TABLE remaining_ledger;")

    elapsed = perf_counter() - start

    print(
        f"AMOUNT_DATE: {matched_count:,} matched "
        f"({elapsed:.2f} seconds)",
        flush=True
    )


# ==========================================================
# 8. RAPPORT DES RESULTATS
# ==========================================================

REPORT_QUERY = """
    SELECT
        status,
        match_method,
        COUNT(*) AS total

    FROM results.ledger_reconciliation

    GROUP BY status, match_method

    ORDER BY status, match_method;
"""


# ==========================================================
# 9. EXECUTION DU PIPELINE COMPLET
# ==========================================================

def run_ledger_reconciliation():

    start = perf_counter()

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                TRUNCATE TABLE
                    results.ledger_reconciliation_lines,
                    results.ledger_reconciliation;
            """)

            cursor.execute(INITIALIZE_QUERY)

            print(
                "\n=== LEDGER RECONCILIATION ===\n",
                flush=True
            )

            match_processor_reference(cursor)

            match_merchant_reference(cursor)

            match_one_to_many(cursor)

            match_amount_date(cursor)

            cursor.execute(REPORT_QUERY)

            rows = cursor.fetchall()

    elapsed = perf_counter() - start

    print(
        f"\nTotal execution time: {elapsed:.2f} seconds",
        flush=True
    )

    return rows


# ==========================================================
# 10. POINT D'ENTREE DU PROGRAMME
# ==========================================================

if __name__ == "__main__":

    rows = run_ledger_reconciliation()

    print("\n=== FINAL RESULTS ===\n")

    for status, method, total in rows:

        print(
            f"{status:12} | "
            f"{method or '-':22} | "
            f"{total:,}"
        )

    total_transactions = sum(
        row[2] for row in rows
    )

    matched_transactions = sum(
        row[2]
        for row in rows
        if row[0] == "MATCHED"
    )

    coverage = (
        matched_transactions / total_transactions * 100
        if total_transactions
        else 0
    )

    print(f"\nTotal transactions: {total_transactions:,}")

    print(f"Matched transactions: {matched_transactions:,}")

    print(f"Coverage: {coverage:.2f}%")
