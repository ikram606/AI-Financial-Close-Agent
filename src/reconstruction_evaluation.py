
import json

from pathlib import Path
from datetime import datetime, timezone

from src.database import get_connection
from src.evaluation import calculate_metrics


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "outputs"


EVALUATION_QUERY = """
WITH predicted AS (
    SELECT
        stmt_line_id,
        ARRAY_AGG(line_id ORDER BY line_id) AS members
    FROM results.reconstructed_payout_lines
    GROUP BY stmt_line_id
),
expected AS (
    SELECT
        b.stmt_line_id,
        ARRAY_AGG(
            DISTINCT l.line_id ORDER BY l.line_id
        ) AS members
    FROM evaluation.truth_payout_bank b
    JOIN evaluation.truth_line_payout l
        ON b.payout_id = l.payout_id
    JOIN evaluation.labels_payout lp
        ON b.payout_id = lp.payout_id
    WHERE lp.is_matchable = TRUE
        AND NOT EXISTS (
            SELECT 1
            FROM source.payouts p
            WHERE p.payout_id = b.payout_id
        )
    GROUP BY b.stmt_line_id
)
SELECT
    COUNT(*) FILTER (
        WHERE p.members = e.members
    ) AS tp,

    COUNT(*) FILTER (
        WHERE p.stmt_line_id IS NOT NULL
        AND (
            e.stmt_line_id IS NULL
            OR p.members <> e.members
        )
    ) AS fp,

    COUNT(*) FILTER (
        WHERE e.stmt_line_id IS NOT NULL
        AND (
            p.stmt_line_id IS NULL
            OR p.members <> e.members
        )
    ) AS fn

FROM predicted p
FULL OUTER JOIN expected e
    ON p.stmt_line_id = e.stmt_line_id;
"""


def evaluate_reconstruction():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute(EVALUATION_QUERY)

            tp, fp, fn = cursor.fetchone()

            metrics = calculate_metrics(tp, fp, fn)

    return {
        "evaluation_date": datetime.now(
            timezone.utc
        ).isoformat(),

        "dataset": "RecBench Small",

        "evaluation_scope": "missing_payouts_exact_members",

        "algorithm": "Subset Sum",

        "metrics": metrics
    }


def save_report(report):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = OUTPUT_DIR / "reconstruction_evaluation.json"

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

    print("\n=== RECONSTRUCTION EVALUATION ===\n")

    print(f"True Positives  : {metrics['tp']:,}")
    print(f"False Positives : {metrics['fp']:,}")
    print(f"False Negatives : {metrics['fn']:,}")

    print(f"\nPrecision : {metrics['precision']:.2%}")
    print(f"Recall    : {metrics['recall']:.2%}")
    print(f"F1-score  : {metrics['f1_score']:.2%}")


if __name__ == "__main__":

    report = evaluate_reconstruction()

    print_report(report)

    output_file = save_report(report)

    print(f"\nReport saved to: {output_file}")
