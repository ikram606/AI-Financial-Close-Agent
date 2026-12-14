
import pytest

from src.database import get_connection
from src import ledger_reconciliation as engine


@pytest.fixture
def cursor(monkeypatch):

    conn = get_connection()

    try:

        with conn.cursor() as cur:

            tables = {
                "source.ledger": "test_ledger",
                "source.settlement_lines": "test_settlement",
                "results.ledger_reconciliation_lines": "test_result_lines",
                "results.ledger_reconciliation": "test_results"
            }

            for original, temporary in tables.items():

                cur.execute(f"""
                    CREATE TEMP TABLE {temporary}
                    (
                        LIKE {original}
                        INCLUDING ALL
                    )
                    ON COMMIT DROP;
                """)

            class TestCursor:

                def execute(self, query, params=None):

                    for original, temporary in tables.items():

                        query = query.replace(
                            original,
                            temporary
                        )

                    return cur.execute(query, params)

                def __getattr__(self, name):

                    return getattr(cur, name)

            yield TestCursor()

    finally:

        conn.rollback()
        conn.close()


def add_ledger(
    cursor,
    txn_id="T1",
    amount=10000,
    processor_ref="REF1",
    currency="EUR",
    order_id="ORD1"
):

    cursor.execute("""
        INSERT INTO source.ledger (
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
            %s, %s, 'charge', 'E0001',
            %s, %s, '2025-01-10 12:00:00+00',
            'adler', %s, 'succeeded'
        );
    """, (
        txn_id,
        order_id,
        currency,
        amount,
        processor_ref
    ))


def add_settlement(
    cursor,
    line_id="L1",
    amount=10000,
    processor_ref="REF1",
    currency="EUR",
    merchant_ref="ORD1",
    sales_date="2025-01-10"
):

    cursor.execute("""
        INSERT INTO source.settlement_lines (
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
            fx_rate,
            sales_date
        )

        VALUES (
            %s, 'adler', 'capture',
            %s, %s, 'E0001',
            %s, %s, 100, %s,
            %s, 1.0, %s
        );
    """, (
        line_id,
        processor_ref,
        merchant_ref,
        currency,
        amount,
        amount - 100,
        currency,
        sales_date
    ))


def run_matching(cursor):

    cursor.execute(engine.INITIALIZE_QUERY)

    engine.match_processor_reference(cursor)

    engine.match_merchant_reference(cursor)

    engine.match_one_to_many(cursor)

    engine.match_amount_date(cursor)


def get_result(cursor, txn_id="T1"):

    cursor.execute("""
        SELECT status, match_method

        FROM results.ledger_reconciliation

        WHERE txn_id = %s;
    """, (txn_id,))

    return cursor.fetchone()


def get_linked_lines(cursor, txn_id="T1"):

    cursor.execute("""
        SELECT line_id

        FROM results.ledger_reconciliation_lines

        WHERE txn_id = %s

        ORDER BY line_id;
    """, (txn_id,))

    return [
        row[0]
        for row in cursor.fetchall()
    ]


# ==========================================================
# TEST 1 : CORRESPONDANCE EXACTE
# ==========================================================

def test_exact_match(cursor):

    add_ledger(cursor)
    add_settlement(cursor)

    run_matching(cursor)

    assert get_result(cursor) == (
        "MATCHED",
        "PROCESSOR_REFERENCE"
    )

    assert get_linked_lines(cursor) == ["L1"]


# ==========================================================
# TEST 2 : MONTANTS DIFFERENTS
# ==========================================================

def test_amount_mismatch(cursor):

    add_ledger(cursor, amount=10000)

    add_settlement(cursor, amount=12000)

    run_matching(cursor)

    assert get_result(cursor)[0] == "UNMATCHED"

    assert get_linked_lines(cursor) == []


# ==========================================================
# TEST 3 : DEVISES DIFFERENTES
# ==========================================================

def test_currency_mismatch(cursor):

    add_ledger(cursor, currency="EUR")

    add_settlement(cursor, currency="USD")

    run_matching(cursor)

    assert get_result(cursor)[0] == "UNMATCHED"


# ==========================================================
# TEST 4 : DATE HORS TOLERANCE
# ==========================================================

def test_date_outside_tolerance(cursor):

    add_ledger(cursor)

    add_settlement(
        cursor,
        sales_date="2025-01-15"
    )

    run_matching(cursor)

    assert get_result(cursor)[0] == "UNMATCHED"


# ==========================================================
# TEST 5 : DECALAGE DE DATE AUTORISE
# ==========================================================

def test_date_within_tolerance(cursor):

    add_ledger(cursor)

    add_settlement(
        cursor,
        sales_date="2025-01-11"
    )

    run_matching(cursor)

    assert get_result(cursor)[0] == "MATCHED"


# ==========================================================
# TEST 6 : REFERENCE PRESTATAIRE MANQUANTE
# ==========================================================

def test_missing_processor_reference(cursor):

    add_ledger(
        cursor,
        processor_ref=None
    )

    add_settlement(cursor)

    run_matching(cursor)

    assert get_result(cursor) == (
        "MATCHED",
        "MERCHANT_REFERENCE"
    )


# ==========================================================
# TEST 7 : RAPPROCHEMENT PAR MONTANT ET DATE
# ==========================================================

def test_amount_date_match(cursor):

    add_ledger(
        cursor,
        processor_ref=None
    )

    add_settlement(
        cursor,
        merchant_ref=None
    )

    run_matching(cursor)

    assert get_result(cursor) == (
        "MATCHED",
        "AMOUNT_DATE"
    )


# ==========================================================
# TEST 8 : CANDIDATS AMBIGUS
# ==========================================================

def test_ambiguous_candidates(cursor):

    add_ledger(cursor)

    add_settlement(
        cursor,
        line_id="L1"
    )

    add_settlement(
        cursor,
        line_id="L2"
    )

    run_matching(cursor)

    assert get_result(cursor)[0] == "AMBIGUOUS"

    assert get_linked_lines(cursor) == []


# ==========================================================
# TEST 9 : ONE-TO-MANY VALIDE
# ==========================================================

def test_one_to_many_valid(cursor):

    add_ledger(
        cursor,
        amount=10000
    )

    add_settlement(
        cursor,
        line_id="L1",
        amount=4000,
        processor_ref="REF1-1"
    )

    add_settlement(
        cursor,
        line_id="L2",
        amount=6000,
        processor_ref="REF1-2"
    )

    run_matching(cursor)

    assert get_result(cursor) == (
        "MATCHED",
        "ONE_TO_MANY"
    )

    assert get_linked_lines(cursor) == [
        "L1", "L2"
    ]


# ==========================================================
# TEST 10 : ONE-TO-MANY INVALIDE
# ==========================================================

def test_one_to_many_invalid(cursor):

    add_ledger(
        cursor,
        amount=10000
    )

    add_settlement(
        cursor,
        line_id="L1",
        amount=4000,
        processor_ref="REF1-1"
    )

    add_settlement(
        cursor,
        line_id="L2",
        amount=5000,
        processor_ref="REF1-2"
    )

    run_matching(cursor)

    assert get_result(cursor)[0] == "UNMATCHED"

    assert get_linked_lines(cursor) == []


# ==========================================================
# TEST 11 : CONFLIT ENTRE DEUX TRANSACTIONS
# ==========================================================

def test_no_double_matching(cursor):

    add_ledger(
        cursor,
        txn_id="T1"
    )

    add_ledger(
        cursor,
        txn_id="T2"
    )

    add_settlement(cursor)

    run_matching(cursor)

    assert get_result(cursor, "T1")[0] == "AMBIGUOUS"

    assert get_result(cursor, "T2")[0] == "AMBIGUOUS"

    assert get_linked_lines(cursor, "T1") == []

    assert get_linked_lines(cursor, "T2") == []
 