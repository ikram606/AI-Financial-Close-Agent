
import pytest

from src.database import get_connection

from src.anomaly_detection import (
    ANOMALY_RULES,
    build_anomaly_query
)


# ==========================================================
# 1. TABLES TEMPORAIRES
# ==========================================================

TABLES = {
    "source.ledger": "test_ledger",
    "source.settlement_lines": "test_settlement_lines",
    "source.payouts": "test_payouts",
    "results.ledger_reconciliation": "test_ledger_reconciliation",
    "results.settlement_reconciliation": "test_settlement_reconciliation",
    "results.bank_reconciliation": "test_bank_reconciliation",
    "results.reconstructed_payouts": "test_reconstructed_payouts",
    "results.anomalies": "test_anomalies"
}


@pytest.fixture
def cursor():

    conn = get_connection()

    try:

        with conn.cursor() as cur:

            for original, temporary in TABLES.items():

                cur.execute(f"""
                    CREATE TEMP TABLE {temporary}
                    (LIKE {original} INCLUDING ALL)
                    ON COMMIT DROP
                """)

            yield cur

    finally:

        conn.rollback()
        conn.close()


# ==========================================================
# 2. FONCTIONS UTILITAIRES
# ==========================================================

def run_rule(cursor, rule_name):

    query = build_anomaly_query(
        ANOMALY_RULES[rule_name]
    )

    for original, temporary in TABLES.items():

        query = query.replace(
            original,
            temporary
        )

    cursor.execute(query)


def count_alerts(cursor, anomaly_type):

    cursor.execute("""
        SELECT COUNT(*)
        FROM test_anomalies
        WHERE anomaly_type = %s
    """, (anomaly_type,))

    return cursor.fetchone()[0]


def add_ledger(cursor, txn_id, processor_ref="REF001"):

    cursor.execute("""
        INSERT INTO test_ledger (
            txn_id,
            order_id,
            type,
            entity_id,
            currency,
            amount_minor,
            created_at,
            processor,
            processor_ref,
            status
        )
        VALUES (
            %s, 'ORD001', 'charge',
            'E0001', 'EUR', 10000,
            '2025-01-01 12:00:00+00',
            'adler', %s, 'completed'
        )
    """, (txn_id, processor_ref))


def add_settlement(
    cursor,
    line_id,
    amount=9700,
    payout_id=None
):

    cursor.execute("""
        INSERT INTO test_settlement_lines (
            line_id,
            processor,
            line_type,
            processor_txn_ref,
            merchant_ref,
            entity_id,
            gross_currency,
            gross_amount_minor,
            fee_amount_minor,
            net_amount_minor,
            settle_currency,
            sales_date,
            payout_id
        )
        VALUES (
            %s, 'adler', 'capture',
            'REF001', 'ORD001', 'E0001',
            'EUR', 10000, 300,
            %s, 'EUR', '2025-01-01', %s
        )
    """, (line_id, amount, payout_id))


def add_ledger_result(cursor, txn_id, status):

    method = (
        "PROCESSOR_REFERENCE"
        if status == "MATCHED"
        else None
    )

    cursor.execute("""
        INSERT INTO test_ledger_reconciliation (
            txn_id,
            status,
            match_method,
            candidate_count
        )
        VALUES (%s, %s, %s, %s)
    """, (
        txn_id,
        status,
        method,
        2 if status == "AMBIGUOUS"
        else 1 if status == "MATCHED"
        else 0
    ))


def add_settlement_result(
    cursor,
    line_id,
    status,
    reason=None
):

    cursor.execute("""
        INSERT INTO test_settlement_reconciliation (
            line_id,
            net_amount_minor,
            status,
            reason
        )
        VALUES (%s, 9700, %s, %s)
    """, (line_id, status, reason))


# ==========================================================
# 3. TESTS DES DOUBLONS
# ==========================================================

def test_normal_transaction(cursor):

    add_settlement(cursor, "L001")

    run_rule(cursor, "DUPLICATE_SETTLEMENT")

    assert count_alerts(
        cursor, "DUPLICATE_SETTLEMENT"
    ) == 0


def test_duplicate_detected(cursor):

    add_settlement(cursor, "L001")
    add_settlement(cursor, "L002")

    run_rule(cursor, "DUPLICATE_SETTLEMENT")

    assert count_alerts(
        cursor, "DUPLICATE_SETTLEMENT"
    ) == 1

    cursor.execute("""
        SELECT evidence -> 'line_ids'
        FROM test_anomalies
    """)

    assert cursor.fetchone()[0] == ["L001", "L002"]


def test_different_amounts(cursor):

    add_settlement(cursor, "L001", 9700)
    add_settlement(cursor, "L002", 9500)

    run_rule(cursor, "DUPLICATE_SETTLEMENT")

    assert count_alerts(
        cursor, "DUPLICATE_SETTLEMENT"
    ) == 0


# ==========================================================
# 4. TESTS DES REFERENCES MANQUANTES
# ==========================================================

@pytest.mark.parametrize(
    "status, expected_severity",
    [
        ("MATCHED", "LOW"),
        ("UNMATCHED", "MEDIUM"),
        ("AMBIGUOUS", "MEDIUM")
    ]
)
def test_missing_reference(
    cursor,
    status,
    expected_severity
):

    add_ledger(cursor, "T001", None)

    add_ledger_result(cursor, "T001", status)

    run_rule(cursor, "MISSING_LEDGER_REFERENCE")

    cursor.execute("""
        SELECT severity
        FROM test_anomalies
    """)

    assert cursor.fetchone()[0] == expected_severity


def test_existing_reference(cursor):

    add_ledger(cursor, "T001", "REF001")

    run_rule(cursor, "MISSING_LEDGER_REFERENCE")

    assert count_alerts(
        cursor, "MISSING_LEDGER_REFERENCE"
    ) == 0


# ==========================================================
# 5. TESTS DES RAPPROCHEMENTS LEDGER
# ==========================================================

@pytest.mark.parametrize(
    "status, rule",
    [
        ("AMBIGUOUS", "LEDGER_AMBIGUOUS"),
        ("UNMATCHED", "LEDGER_UNMATCHED")
    ]
)
def test_ledger_issue(cursor, status, rule):

    add_ledger(cursor, "T001")

    add_ledger_result(cursor, "T001", status)

    run_rule(cursor, rule)

    assert count_alerts(cursor, rule) == 1


def test_matched_ledger(cursor):

    add_ledger(cursor, "T001")

    add_ledger_result(cursor, "T001", "MATCHED")

    run_rule(cursor, "LEDGER_AMBIGUOUS")
    run_rule(cursor, "LEDGER_UNMATCHED")

    assert count_alerts(
        cursor, "LEDGER_AMBIGUOUS"
    ) == 0

    assert count_alerts(
        cursor, "LEDGER_UNMATCHED"
    ) == 0


# ==========================================================
# 6. TEST SETTLEMENT NON RAPPROCHE
# ==========================================================

def test_unmatched_settlement(cursor):

    add_settlement(cursor, "L001")

    add_settlement_result(
        cursor,
        "L001",
        "UNMATCHED",
        "NO_PAYOUT_ASSOCIATION"
    )

    run_rule(cursor, "SETTLEMENT_UNMATCHED")

    assert count_alerts(
        cursor, "SETTLEMENT_UNMATCHED"
    ) == 1


# ==========================================================
# 7. TEST REFERENCE PAYOUT MANQUANTE
# ==========================================================

def test_missing_payout(cursor):

    add_settlement(cursor, "L001")

    add_settlement_result(
        cursor,
        "L001",
        "UNMATCHED",
        "NO_PAYOUT_ASSOCIATION"
    )

    run_rule(cursor, "MISSING_PAYOUT_REFERENCE")

    assert count_alerts(
        cursor, "MISSING_PAYOUT_REFERENCE"
    ) == 1

    cursor.execute("""
        SELECT severity
        FROM test_anomalies
    """)

    assert cursor.fetchone()[0] == "MEDIUM"


def test_reconstructed_missing_payout(cursor):

    add_settlement(cursor, "L001")

    cursor.execute("""
        INSERT INTO test_settlement_reconciliation (
            line_id,
            reconstructed_stmt_line_id,
            net_amount_minor,
            status,
            match_method
        )
        VALUES (
            'L001', 'S001', 9700,
            'MATCHED', 'SUBSET_SUM'
        )
    """)

    run_rule(cursor, "MISSING_PAYOUT_REFERENCE")

    cursor.execute("""
        SELECT severity
        FROM test_anomalies
    """)

    assert cursor.fetchone()[0] == "LOW"


# ==========================================================
# 8. TEST INCOHERENCES FINANCIERES
# ==========================================================

@pytest.mark.parametrize(
    "reason, expected_severity",
    [
        ("PAYOUT_AMOUNT_MISMATCH", "CRITICAL"),
        ("CURRENCY_MISMATCH", "CRITICAL"),
        ("ENTITY_MISMATCH", "HIGH")
    ]
)
def test_financial_inconsistency(
    cursor,
    reason,
    expected_severity
):

    add_settlement(cursor, "L001")

    add_settlement_result(
        cursor,
        "L001",
        "INCONSISTENT",
        reason
    )

    run_rule(cursor, "SETTLEMENT_INCONSISTENCY")

    cursor.execute("""
        SELECT severity
        FROM test_anomalies
    """)

    assert cursor.fetchone()[0] == expected_severity


# ==========================================================
# 9. TEST RAPPROCHEMENT BANCAIRE
# ==========================================================

def test_bank_issue(cursor):

    cursor.execute("""
        INSERT INTO test_payouts (
            payout_id,
            payout_ref,
            processor,
            entity_id,
            settle_currency,
            amount_minor,
            line_count,
            sales_date,
            expected_arrival_date
        )
        VALUES (
            'P001', 'PAY001', 'adler',
            'E0001', 'EUR', 9700, 1,
            '2025-01-01', '2025-01-02'
        )
    """)

    cursor.execute("""
        INSERT INTO test_bank_reconciliation (
            payout_id,
            status,
            candidate_count
        )
        VALUES ('P001', 'UNMATCHED', 0)
    """)

    run_rule(cursor, "BANK_RECONCILIATION_ISSUE")

    assert count_alerts(
        cursor, "BANK_RECONCILIATION_ISSUE"
    ) == 1


# ==========================================================
# 10. TEST RECONSTRUCTION AMBIGUE
# ==========================================================

def test_reconstruction_issue(cursor):

    cursor.execute("""
        INSERT INTO test_reconstructed_payouts (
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
        VALUES (
            'S001', 'adler', 'E0001',
            'EUR', 9700, '2025-01-02',
            'AMBIGUOUS', 4, 2
        )
    """)

    run_rule(cursor, "RECONSTRUCTION_ISSUE")

    assert count_alerts(
        cursor, "RECONSTRUCTION_ISSUE"
    ) == 1


# ==========================================================
# 11. TEST ABSENCE DE DUPLICATION DES ALERTES
# ==========================================================

def test_idempotency(cursor):

    add_settlement(cursor, "L001")
    add_settlement(cursor, "L002")

    run_rule(cursor, "DUPLICATE_SETTLEMENT")
    run_rule(cursor, "DUPLICATE_SETTLEMENT")

    assert count_alerts(
        cursor, "DUPLICATE_SETTLEMENT"
    ) == 1


# ==========================================================
# 12. TEST CONSERVATION DE LA DECISION HUMAINE
# ==========================================================

def test_preserve_human_decision(cursor):

    add_settlement(cursor, "L001")
    add_settlement(cursor, "L002")

    run_rule(cursor, "DUPLICATE_SETTLEMENT")

    cursor.execute("""
        UPDATE test_anomalies

        SET
            status = 'RESOLVED',
            resolved_at = NOW(),
            resolution_note = 'Validated by accountant'
    """)

    run_rule(cursor, "DUPLICATE_SETTLEMENT")

    cursor.execute("""
        SELECT status, resolution_note
        FROM test_anomalies
    """)

    status, note = cursor.fetchone()

    assert status == "RESOLVED"

    assert note == "Validated by accountant"
