
import json

from pathlib import Path
from datetime import datetime, timezone

from src.database import get_connection
from src.evaluation import calculate_metrics


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "outputs"


# ==========================================================
# 1. EVALUATION DES ASSOCIATIONS INDIVIDUELLES
# ==========================================================

PAIR_EVALUATION_QUERY = """
    WITH predictions AS (

        SELECT txn_id, line_id

        FROM results.ledger_reconciliation_lines
    ),

    ground_truth AS (

        SELECT t.txn_id, t.line_id

        FROM evaluation.truth_ledger_processor t

        JOIN evaluation.labels_ledger l
            ON t.txn_id = l.txn_id

        WHERE l.is_matchable = TRUE
    )

    SELECT

        COUNT(*) FILTER (
            WHERE p.txn_id IS NOT NULL
            AND t.txn_id IS NOT NULL
        ) AS tp,

        COUNT(*) FILTER (
            WHERE p.txn_id IS NOT NULL
            AND t.txn_id IS NULL
        ) AS fp,

        COUNT(*) FILTER (
            WHERE p.txn_id IS NULL
            AND t.txn_id IS NOT NULL
        ) AS fn

    FROM predictions p

    FULL OUTER JOIN ground_truth t
        ON p.txn_id = t.txn_id
        AND p.line_id = t.line_id;
"""


# ==========================================================
# 2. EVALUATION DES TRANSACTIONS COMPLETES
# ==========================================================

GROUP_EVALUATION_QUERY = """
    WITH predictions AS (

        SELECT
            txn_id,

            ARRAY_AGG(
                line_id ORDER BY line_id
            ) AS lines

        FROM results.ledger_reconciliation_lines

        GROUP BY txn_id
    ),

    ground_truth AS (

        SELECT
            t.txn_id,

            ARRAY_AGG(
                DISTINCT t.line_id ORDER BY t.line_id
            ) AS lines

        FROM evaluation.truth_ledger_processor t

        JOIN evaluation.labels_ledger l
            ON t.txn_id = l.txn_id

        WHERE l.is_matchable = TRUE

        GROUP BY t.txn_id
    )

    SELECT

        COUNT(*) FILTER (
            WHERE p.lines = t.lines
        ) AS tp,

        COUNT(*) FILTER (
            WHERE p.txn_id IS NOT NULL
            AND p.lines IS DISTINCT FROM t.lines
        ) AS fp,

        COUNT(*) FILTER (
            WHERE t.txn_id IS NOT NULL
            AND p.lines IS DISTINCT FROM t.lines
        ) AS fn

    FROM predictions p

    FULL OUTER JOIN ground_truth t
        ON p.txn_id = t.txn_id;
"""


# ==========================================================
# 3. EVALUATION PAR METHODE
# ==========================================================

METHOD_EVALUATION_QUERY = """
    SELECT
        r.match_method,

        COUNT(*) AS total_predictions,

        COUNT(*) FILTER (
            WHERE t.line_id IS NOT NULL
            AND l.is_matchable = TRUE
        ) AS correct_predictions,

        COUNT(*) FILTER (
            WHERE t.line_id IS NULL
            OR l.is_matchable IS DISTINCT FROM TRUE
        ) AS incorrect_predictions

    FROM results.ledger_reconciliation_lines p

    JOIN results.ledger_reconciliation r
        ON p.txn_id = r.txn_id

    LEFT JOIN evaluation.truth_ledger_processor t
        ON p.txn_id = t.txn_id
        AND p.line_id = t.line_id

    LEFT JOIN evaluation.labels_ledger l
        ON p.txn_id = l.txn_id

    GROUP BY r.match_method

    ORDER BY r.match_method;
"""


# ==========================================================
# 4. COUVERTURE PAR SCENARIO
# ==========================================================

SCENARIO_EVALUATION_QUERY = """
    SELECT
        l.match_type,

        COUNT(*) AS total,

        COUNT(*) FILTER (
            WHERE r.status = 'MATCHED'
        ) AS matched,

        COUNT(*) FILTER (
            WHERE r.status = 'AMBIGUOUS'
        ) AS ambiguous,

        COUNT(*) FILTER (
            WHERE r.status = 'UNMATCHED'
        ) AS unmatched

    FROM evaluation.labels_ledger l

    JOIN results.ledger_reconciliation r
        ON l.txn_id = r.txn_id

    GROUP BY l.match_type

    ORDER BY total DESC;
"""


# ==========================================================
# 5. EXECUTION DE L'EVALUATION
# ==========================================================

def evaluate_ledger_reconciliation():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute(PAIR_EVALUATION_QUERY)

            tp, fp, fn = cursor.fetchone()

            pair_metrics = calculate_metrics(
                tp, fp, fn
            )

            cursor.execute(GROUP_EVALUATION_QUERY)

            tp, fp, fn = cursor.fetchone()

            group_metrics = calculate_metrics(
                tp, fp, fn
            )

            cursor.execute(METHOD_EVALUATION_QUERY)

            methods = {}

            for method, total, correct, incorrect in cursor.fetchall():

                methods[method] = {
                    "total_predictions": total,
                    "correct_predictions": correct,
                    "incorrect_predictions": incorrect,
                    "precision": correct / total if total else 0.0
                }

            cursor.execute(SCENARIO_EVALUATION_QUERY)

            scenarios = {}

            for scenario, total, matched, ambiguous, unmatched in cursor.fetchall():

                scenarios[scenario] = {
                    "total": total,
                    "matched": matched,
                    "ambiguous": ambiguous,
                    "unmatched": unmatched,
                    "coverage": matched / total if total else 0.0
                }

    return {
        "evaluation_date": datetime.now(
            timezone.utc
        ).isoformat(),

        "dataset": "RecBench Small",

        "evaluation_scope": "matchable_ledger_processor",

        "pair_metrics": pair_metrics,

        "group_metrics": group_metrics,

        "methods": methods,

        "scenarios": scenarios
    }


# ==========================================================
# 6. SAUVEGARDE DU RAPPORT
# ==========================================================

def save_report(report):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = OUTPUT_DIR / "ledger_evaluation.json"

    with output_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(f"\nReport saved: {output_path}")


# ==========================================================
# 7. AFFICHAGE DES RESULTATS
# ==========================================================

def print_metrics(title, metrics):

    print(f"\n=== {title} ===\n")

    print(f"TP: {metrics['tp']:,}")
    print(f"FP: {metrics['fp']:,}")
    print(f"FN: {metrics['fn']:,}")

    print(f"Precision: {metrics['precision']:.2%}")
    print(f"Recall: {metrics['recall']:.2%}")
    print(f"F1-score: {metrics['f1_score']:.2%}")


def print_report(report):

    print_metrics(
        "PAIR EVALUATION",
        report["pair_metrics"]
    )

    print_metrics(
        "GROUP EVALUATION",
        report["group_metrics"]
    )

    print("\n=== METHODS ===\n")

    for method, metrics in report["methods"].items():

        print(
            f"{method:22} | "
            f"Correct: {metrics['correct_predictions']:,} | "
            f"Incorrect: {metrics['incorrect_predictions']:,} | "
            f"Precision: {metrics['precision']:.2%}"
        )

    print("\n=== SCENARIOS ===\n")

    for scenario, metrics in report["scenarios"].items():

        print(
            f"{scenario:15} | "
            f"Matched: {metrics['matched']:,} | "
            f"Coverage: {metrics['coverage']:.2%}"
        )


# ==========================================================
# 8. POINT D'ENTREE
# ==========================================================

if __name__ == "__main__":

    report = evaluate_ledger_reconciliation()

    print_report(report)

    save_report(report)
