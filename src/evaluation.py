
import json
from pathlib import Path
from datetime import datetime, timezone

from src.database import get_connection


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "outputs"


EVALUATION_QUERY = """
WITH predictions AS (
    SELECT payout_id, stmt_line_id
    FROM results.bank_reconciliation
    WHERE status = 'MATCHED'
),
ground_truth AS (
    SELECT t.payout_id, t.stmt_line_id
    FROM evaluation.truth_payout_bank t
    JOIN evaluation.labels_payout l
        ON t.payout_id = l.payout_id
    WHERE l.is_matchable = TRUE
),
comparison AS (
    SELECT
        p.payout_id AS predicted_id,
        t.payout_id AS truth_id
    FROM predictions p
    FULL OUTER JOIN ground_truth t
        ON p.payout_id = t.payout_id
        AND p.stmt_line_id = t.stmt_line_id
)
SELECT
    COUNT(*) FILTER (
        WHERE predicted_id IS NOT NULL
        AND truth_id IS NOT NULL
    ) AS tp,
    COUNT(*) FILTER (
        WHERE predicted_id IS NOT NULL
        AND truth_id IS NULL
    ) AS fp,
    COUNT(*) FILTER (
        WHERE predicted_id IS NULL
        AND truth_id IS NOT NULL
    ) AS fn
FROM comparison;
"""


METHOD_EVALUATION_QUERY = """
SELECT
    r.match_method,
    COUNT(*) AS total_predictions,
    COUNT(*) FILTER (
        WHERE t.payout_id IS NOT NULL
        AND l.is_matchable = TRUE
    ) AS correct_predictions
FROM results.bank_reconciliation r
LEFT JOIN evaluation.truth_payout_bank t
    ON r.payout_id = t.payout_id
    AND r.stmt_line_id = t.stmt_line_id
LEFT JOIN evaluation.labels_payout l
    ON t.payout_id = l.payout_id
WHERE r.status = 'MATCHED'
GROUP BY r.match_method
ORDER BY r.match_method;
"""


def calculate_metrics(tp, fp, fn):

    precision = tp / (tp + fp) if tp + fp > 0 else 0.0

    recall = tp / (tp + fn) if tp + fn > 0 else 0.0

    f1_score = (
        2 * precision * recall / (precision + recall)
        if precision + recall > 0
        else 0.0
    )

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1_score": f1_score
    }


def evaluate_bank_reconciliation():

    with get_connection() as conn:
        with conn.cursor() as cursor:

            cursor.execute(EVALUATION_QUERY)

            tp, fp, fn = cursor.fetchone()

            metrics = calculate_metrics(tp, fp, fn)

            cursor.execute(METHOD_EVALUATION_QUERY)

            rows = cursor.fetchall()

    methods = {}

    for method, total, correct in rows:

        methods[method] = {
            "total_predictions": total,
            "correct_predictions": correct,
            "incorrect_predictions": total - correct,
            "precision": correct / total if total > 0 else 0.0
        }

    report = {
        "evaluation_date": datetime.now(timezone.utc).isoformat(),
        "dataset": "RecBench Small",
        "evaluation_scope": "matchable_payout_bank_pairs",
        "metrics": metrics,
        "methods": methods
    }

    return report


def save_report(report):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = OUTPUT_DIR / "bank_evaluation.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, ensure_ascii=False)

    return output_file


def print_report(report):

    metrics = report["metrics"]

    print("\n=== BANK RECONCILIATION EVALUATION ===\n")

    print(f"True Positives  : {metrics['tp']:,}")
    print(f"False Positives : {metrics['fp']:,}")
    print(f"False Negatives : {metrics['fn']:,}")

    print(f"\nPrecision : {metrics['precision']:.2%}")
    print(f"Recall    : {metrics['recall']:.2%}")
    print(f"F1-score  : {metrics['f1_score']:.2%}")

    print("\n=== PERFORMANCE BY METHOD ===\n")

    for method, values in report["methods"].items():

        print(f"Method    : {method}")
        print(f"Total     : {values['total_predictions']:,}")
        print(f"Correct   : {values['correct_predictions']:,}")
        print(f"Incorrect : {values['incorrect_predictions']:,}")
        print(f"Precision : {values['precision']:.2%}")
        print()


if __name__ == "__main__":

    report = evaluate_bank_reconciliation()

    print_report(report)

    output_file = save_report(report)

    print(f"Report saved to: {output_file}")
