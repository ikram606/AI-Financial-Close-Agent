
import json

from pathlib import Path
from datetime import datetime, timezone

from src.database import get_connection
from src.evaluation import calculate_metrics


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "outputs"


PREDICTIONS_CTE = """
WITH predictions AS (

    SELECT
        line_id,
        payout_id,
        match_method
    FROM results.settlement_reconciliation
    WHERE status = 'MATCHED'
        AND match_method = 'DIRECT_REFERENCE'

    UNION ALL

    SELECT
        r.line_id,
        t.payout_id,
        r.match_method
    FROM results.settlement_reconciliation r
    LEFT JOIN evaluation.truth_payout_bank t
        ON r.reconstructed_stmt_line_id = t.stmt_line_id
    WHERE r.status = 'MATCHED'
        AND r.match_method = 'SUBSET_SUM'
)
"""


EVALUATION_QUERY = PREDICTIONS_CTE + """
, comparison AS (

    SELECT
        p.line_id AS predicted_id,
        t.line_id AS truth_id

    FROM predictions p

    FULL OUTER JOIN evaluation.truth_line_payout t
        ON p.line_id = t.line_id
        AND p.payout_id = t.payout_id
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


METHOD_EVALUATION_QUERY = PREDICTIONS_CTE + """
SELECT
    p.match_method,

    COUNT(*) AS total_predictions,

    COUNT(*) FILTER (
        WHERE t.line_id IS NOT NULL
    ) AS correct_predictions

FROM predictions p

LEFT JOIN evaluation.truth_line_payout t
    ON p.line_id = t.line_id
    AND p.payout_id = t.payout_id

GROUP BY p.match_method
ORDER BY p.match_method;
"""


def evaluate_settlement_reconciliation():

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
            "precision": correct / total if total else 0.0
        }

    return {
        "evaluation_date": datetime.now(
            timezone.utc
        ).isoformat(),

        "dataset": "RecBench Small",

        "evaluation_scope": "settlement_line_payout_pairs",

        "metrics": metrics,

        "methods": methods
    }


def save_report(report):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = OUTPUT_DIR / "settlement_evaluation.json"

    with open(output_file, "w", encoding="utf-8") as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    return output_file


def print_report(report):

    metrics = report["metrics"]

    print("\n=== SETTLEMENT EVALUATION ===\n")

    print(f"True Positives  : {metrics['tp']:,}")
    print(f"False Positives : {metrics['fp']:,}")
    print(f"False Negatives : {metrics['fn']:,}")

    print(f"\nPrecision : {metrics['precision']:.4%}")
    print(f"Recall    : {metrics['recall']:.4%}")
    print(f"F1-score  : {metrics['f1_score']:.4%}")

    print("\n=== PERFORMANCE BY METHOD ===\n")

    for method, values in report["methods"].items():

        print(f"\n{method}")

        print(f"Predictions : {values['total_predictions']:,}")
        print(f"Correct     : {values['correct_predictions']:,}")
        print(f"Incorrect   : {values['incorrect_predictions']:,}")
        print(f"Precision   : {values['precision']:.4%}")


if __name__ == "__main__":

    report = evaluate_settlement_reconciliation()

    print_report(report)

    output_file = save_report(report)

    print(f"\nReport saved to: {output_file}")
