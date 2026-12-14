
from time import perf_counter

from src.database import get_connection


# ==========================================================
# 1. FONCTION COMMUNE D'ENREGISTREMENT
# ==========================================================

def build_anomaly_query(detection_query):

    return f"""
        INSERT INTO results.anomalies (
            anomaly_key,
            source_table,
            record_id,
            anomaly_type,
            detection_method,
            severity,
            description,
            amount_minor,
            currency,
            evidence
        )

        {detection_query}

        ON CONFLICT (anomaly_key)

        DO UPDATE SET
            last_detected_at = NOW(),
            severity = EXCLUDED.severity,
            description = EXCLUDED.description,
            amount_minor = EXCLUDED.amount_minor,
            currency = EXCLUDED.currency,
            evidence = EXCLUDED.evidence;
    """


# ==========================================================
# 2. DOUBLONS POTENTIELS
# ==========================================================

DUPLICATE_QUERY = """

    SELECT
        'DUPLICATE_SETTLEMENT:' ||
            MD5(TO_JSONB(line_ids)::TEXT),

        'settlement_lines',
        line_ids[1],
        'DUPLICATE_SETTLEMENT',
        'RULE_BASED',
        'HIGH',

        'Multiple settlement lines share the same reference
         and financial characteristics.',

        net_amount_minor,
        settle_currency,

        JSONB_BUILD_OBJECT(
            'processor', processor,
            'processor_txn_ref', processor_txn_ref,
            'entity_id', entity_id,
            'line_type', line_type,
            'sales_date', sales_date,
            'occurrences', occurrences,
            'line_ids', line_ids,
            'lines_with_payout', lines_with_payout,
            'lines_without_payout',
                occurrences - lines_with_payout
        )

    FROM (

        SELECT
            processor,
            processor_txn_ref,
            entity_id,
            line_type,
            settle_currency,
            net_amount_minor,
            sales_date,

            COUNT(*) AS occurrences,

            ARRAY_AGG(
                line_id ORDER BY line_id
            ) AS line_ids,

            COUNT(payout_id) AS lines_with_payout

        FROM source.settlement_lines

        WHERE processor_txn_ref IS NOT NULL

        GROUP BY
            processor,
            processor_txn_ref,
            entity_id,
            line_type,
            settle_currency,
            net_amount_minor,
            sales_date

        HAVING COUNT(*) > 1

    ) AS duplicate_groups
"""


# ==========================================================
# 3. REFERENCES LEDGER MANQUANTES
# ==========================================================

MISSING_REFERENCE_QUERY = """

    SELECT
        'MISSING_LEDGER_REFERENCE:' || l.txn_id,
        'ledger',
        l.txn_id,
        'MISSING_LEDGER_REFERENCE',
        'RULE_BASED',

        CASE
            WHEN r.status = 'MATCHED' THEN 'LOW'
            ELSE 'MEDIUM'
        END,

        'Ledger transaction has a missing processor reference.',

        l.amount_minor,
        l.currency,

        JSONB_BUILD_OBJECT(
            'processor', l.processor,
            'order_id', l.order_id,
            'entity_id', l.entity_id,
            'processor_ref', l.processor_ref,
            'reconciliation_status', r.status,
            'match_method', r.match_method,
            'created_at', l.created_at
        )

    FROM source.ledger l

    LEFT JOIN results.ledger_reconciliation r
        ON l.txn_id = r.txn_id

    WHERE l.processor_ref IS NULL
"""


# ==========================================================
# 4. RAPPROCHEMENTS LEDGER AMBIGUS
# ==========================================================

LEDGER_AMBIGUOUS_QUERY = """

    SELECT
        'LEDGER_AMBIGUOUS:' || l.txn_id,
        'ledger',
        l.txn_id,
        'LEDGER_AMBIGUOUS',
        'RULE_BASED',
        'HIGH',

        'Multiple or conflicting reconciliation candidates.',

        l.amount_minor,
        l.currency,

        JSONB_BUILD_OBJECT(
            'processor', l.processor,
            'processor_ref', l.processor_ref,
            'order_id', l.order_id,
            'candidate_count', r.candidate_count,
            'reason', r.reason,
            'created_at', l.created_at
        )

    FROM source.ledger l

    JOIN results.ledger_reconciliation r
        ON l.txn_id = r.txn_id

    WHERE r.status = 'AMBIGUOUS'
"""


# ==========================================================
# 5. TRANSACTIONS LEDGER NON RAPPROCHEES
# ==========================================================

LEDGER_UNMATCHED_QUERY = """

    SELECT
        'LEDGER_UNMATCHED:' || l.txn_id,
        'ledger',
        l.txn_id,
        'LEDGER_UNMATCHED',
        'RULE_BASED',
        'HIGH',

        'No reconciliation match was retained.',

        l.amount_minor,
        l.currency,

        JSONB_BUILD_OBJECT(
            'processor', l.processor,
            'processor_ref', l.processor_ref,
            'order_id', l.order_id,
            'reason', r.reason,
            'candidate_count', r.candidate_count,
            'created_at', l.created_at
        )

    FROM source.ledger l

    JOIN results.ledger_reconciliation r
        ON l.txn_id = r.txn_id

    WHERE r.status = 'UNMATCHED'
"""


# ==========================================================
# 6. OPERATIONS SETTLEMENT NON RAPPROCHEES
# ==========================================================

SETTLEMENT_UNMATCHED_QUERY = """

    SELECT
        'SETTLEMENT_UNMATCHED:' || s.line_id,
        'settlement_lines',
        s.line_id,
        'SETTLEMENT_UNMATCHED',
        'RULE_BASED',
        'HIGH',

        'Settlement line has no validated payout association.',

        s.net_amount_minor,
        s.settle_currency,

        JSONB_BUILD_OBJECT(
            'processor', s.processor,
            'processor_txn_ref', s.processor_txn_ref,
            'entity_id', s.entity_id,
            'payout_id', s.payout_id,
            'reason', r.reason,
            'sales_date', s.sales_date
        )

    FROM source.settlement_lines s

    JOIN results.settlement_reconciliation r
        ON s.line_id = r.line_id

    WHERE r.status = 'UNMATCHED'
"""


# ==========================================================
# 7. PROBLEMES DE RAPPROCHEMENT BANCAIRE
# ==========================================================

BANK_RECONCILIATION_QUERY = """

    SELECT
        'BANK_RECONCILIATION_ISSUE:' || p.payout_id,
        'payouts',
        p.payout_id,
        'BANK_RECONCILIATION_ISSUE',
        'RULE_BASED',
        'HIGH',

        'Payout has no validated bank statement match.',

        p.amount_minor,
        p.settle_currency,

        JSONB_BUILD_OBJECT(
            'processor', p.processor,
            'payout_ref', p.payout_ref,
            'reconciliation_status', r.status,
            'candidate_count', r.candidate_count,
            'expected_arrival_date',
                p.expected_arrival_date
        )

    FROM source.payouts p

    JOIN results.bank_reconciliation r
        ON p.payout_id = r.payout_id

    WHERE r.status IN ('AMBIGUOUS', 'UNMATCHED')
"""


# ==========================================================
# 8. PROBLEMES DE RECONSTRUCTION DES VERSEMENTS
# ==========================================================

RECONSTRUCTION_QUERY = """

    SELECT
        'RECONSTRUCTION_ISSUE:' || stmt_line_id,
        'bank_statements',
        stmt_line_id,
        'RECONSTRUCTION_ISSUE',
        'RULE_BASED',
        'HIGH',

        'Missing payout could not be reconstructed uniquely.',

        amount_minor,
        currency,

        JSONB_BUILD_OBJECT(
            'processor', processor,
            'entity_id', entity_id,
            'reconstruction_status', status,
            'candidate_count', candidate_count,
            'solution_count', solution_count,
            'value_date', value_date
        )

    FROM results.reconstructed_payouts

    WHERE status IN ('AMBIGUOUS', 'UNMATCHED')
"""


# ==========================================================
# 9. REFERENCES PAYOUT MANQUANTES
# ==========================================================

MISSING_PAYOUT_QUERY = """

    SELECT
        'MISSING_PAYOUT_REFERENCE:' || s.line_id,
        'settlement_lines',
        s.line_id,
        'MISSING_PAYOUT_REFERENCE',
        'RULE_BASED',

        CASE
            WHEN r.status = 'MATCHED' THEN 'LOW'
            ELSE 'MEDIUM'
        END,

        'Settlement line has a missing original payout reference.',

        s.net_amount_minor,
        s.settle_currency,

        JSONB_BUILD_OBJECT(
            'processor', s.processor,
            'entity_id', s.entity_id,
            'original_payout_id', s.payout_id,
            'reconciliation_status', r.status,
            'match_method', r.match_method,
            'reconstructed_stmt_line_id',
                r.reconstructed_stmt_line_id,
            'sales_date', s.sales_date
        )

    FROM source.settlement_lines s

    LEFT JOIN results.settlement_reconciliation r
        ON s.line_id = r.line_id

    WHERE s.payout_id IS NULL
"""


# ==========================================================
# 10. INCOHERENCES FINANCIERES
# ==========================================================

SETTLEMENT_INCONSISTENCY_QUERY = """

    SELECT
        'SETTLEMENT_INCONSISTENCY:' || s.line_id,
        'settlement_lines',
        s.line_id,
        'SETTLEMENT_INCONSISTENCY',
        'RULE_BASED',

        CASE
            WHEN r.reason IN (
                'PAYOUT_AMOUNT_MISMATCH',
                'CURRENCY_MISMATCH'
            )
            THEN 'CRITICAL'
            ELSE 'HIGH'
        END,

        'Settlement line failed a financial consistency check.',

        s.net_amount_minor,
        s.settle_currency,

        JSONB_BUILD_OBJECT(
            'processor', s.processor,
            'entity_id', s.entity_id,
            'payout_id', s.payout_id,
            'reason', r.reason,
            'sales_date', s.sales_date
        )

    FROM source.settlement_lines s

    JOIN results.settlement_reconciliation r
        ON s.line_id = r.line_id

    WHERE r.status = 'INCONSISTENT'
"""


# ==========================================================
# 11. DICTIONNAIRE DES REGLES
# ==========================================================

ANOMALY_RULES = {
    "DUPLICATE_SETTLEMENT": DUPLICATE_QUERY,
    "MISSING_LEDGER_REFERENCE": MISSING_REFERENCE_QUERY,
    "LEDGER_AMBIGUOUS": LEDGER_AMBIGUOUS_QUERY,
    "LEDGER_UNMATCHED": LEDGER_UNMATCHED_QUERY,
    "SETTLEMENT_UNMATCHED": SETTLEMENT_UNMATCHED_QUERY,
    "BANK_RECONCILIATION_ISSUE": BANK_RECONCILIATION_QUERY,
    "RECONSTRUCTION_ISSUE": RECONSTRUCTION_QUERY,
    "MISSING_PAYOUT_REFERENCE": MISSING_PAYOUT_QUERY,
    "SETTLEMENT_INCONSISTENCY": SETTLEMENT_INCONSISTENCY_QUERY
}


# ==========================================================
# 12. EXECUTION DU MOTEUR
# ==========================================================

def run_anomaly_detection():

    start = perf_counter()

    total_detected = 0

    with get_connection() as conn:

        with conn.cursor() as cursor:

            print("\n=== ANOMALY DETECTION ===\n")

            for rule_name, detection_query in ANOMALY_RULES.items():

                rule_start = perf_counter()

                query = build_anomaly_query(detection_query)

                cursor.execute(query)

                count = cursor.rowcount

                total_detected += count

                elapsed = perf_counter() - rule_start

                print(
                    f"{rule_name}: "
                    f"{count:,} detected "
                    f"({elapsed:.2f} seconds)"
                )

    print(f"\nTotal alerts detected: {total_detected:,}")

    print(
        f"Total execution time: "
        f"{perf_counter() - start:.2f} seconds"
    )


if __name__ == "__main__":

    run_anomaly_detection()
