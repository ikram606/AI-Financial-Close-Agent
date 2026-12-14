
import json

from pathlib import Path
from datetime import datetime, timezone

from src.database import get_connection
from src.evaluation import calculate_metrics


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "outputs"


# ==========================================================
# 1. EVALUATION DES GROUPES DE DOUBLONS
# ==========================================================

DUPLICATE_EVALUATION_QUERY = """

    WITH duplicate_group_ids AS (

        SELECT DISTINCT dup_group_id

        FROM evaluation.labels_processor

        WHERE role = 'duplicate'
          AND dup_group_id IS NOT NULL
    ),

    ground_truth AS (

        SELECT
            l.dup_group_id,

            ARRAY_AGG(
                l.line_id ORDER BY l.line_id
            ) AS line_ids

        FROM evaluation.labels_processor l

        JOIN duplicate_group_ids g
            ON l.dup_group_id = g.dup_group_id

        GROUP BY l.dup_group_id
    ),

    predictions AS (

        SELECT
            a.anomaly_id,

            ARRAY(

                SELECT value

                FROM JSONB_ARRAY_ELEMENTS_TEXT(
                    a.evidence -> 'line_ids'
                )

                ORDER BY value

            ) AS line_ids

        FROM results.anomalies a

        WHERE a.anomaly_type = 'DUPLICATE_SETTLEMENT'
    )

    SELECT

        COUNT(*) FILTER (
            WHERE p.anomaly_id IS NOT NULL
              AND g.dup_group_id IS NOT NULL
        ) AS tp,

        COUNT(*) FILTER (
            WHERE p.anomaly_id IS NOT NULL
              AND g.dup_group_id IS NULL
        ) AS fp,

        COUNT(*) FILTER (
            WHERE p.anomaly_id IS NULL
              AND g.dup_group_id IS NOT NULL
        ) AS fn

    FROM predictions p

    FULL OUTER JOIN ground_truth g
        ON p.line_ids = g.line_ids;
"""


# ==========================================================
# 2. DISTRIBUTION DES ALERTES
# ==========================================================

ANOMALY_DISTRIBUTION_QUERY = """

    SELECT
        anomaly_type,
        severity,
        COUNT(*) AS total

    FROM results.anomalies

    GROUP BY anomaly_type, severity

    ORDER BY anomaly_type, severity;
"""


# ==========================================================
# 3. EVALUATION
# ==========================================================

def evaluate_anomalies():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute(DUPLICATE_EVALUATION_QUERY)

            tp, fp, fn = cursor.fetchone()

            duplicate_metrics = calculate_metrics(
                tp, fp, fn
            )

            cursor.execute(ANOMALY_DISTRIBUTION_QUERY)

            distribution = []

            for anomaly_type, severity, total in cursor.fetchall():

                distribution.append({
                    "anomaly_type": anomaly_type,
                    "severity": severity,
                    "total": total
                })

    return {

        "evaluation_date": datetime.now(
            timezone.utc
        ).isoformat(),

        "dataset": "RecBench Small",

        "evaluation_scope": "exact_duplicate_group_membership",

        "duplicate_metrics": duplicate_metrics,

        "total_alerts": sum(
            item["total"] for item in distribution
        ),

        "anomaly_distribution": distribution
    }


# ==========================================================
# 4. SAUVEGARDE DU RAPPORT
# ==========================================================

def save_report(report):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = OUTPUT_DIR / "anomaly_evaluation.json"

    with open(output_path, "w", encoding="utf-8") as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(f"\nReport saved: {output_path}")


# ==========================================================
# 5. AFFICHAGE DES RESULTATS
# ==========================================================

def print_report(report):

    metrics = report["duplicate_metrics"]

    print("\n=== ANOMALY EVALUATION ===\n")

    print("Duplicate group detection:")

    print(f"True Positives:  {metrics['tp']:,}")
    print(f"False Positives: {metrics['fp']:,}")
    print(f"False Negatives: {metrics['fn']:,}")

    print(f"Precision: {metrics['precision']:.2%}")
    print(f"Recall:    {metrics['recall']:.2%}")
    print(f"F1-score:  {metrics['f1_score']:.2%}")

    print("\n=== ANOMALY DISTRIBUTION ===\n")

    for item in report["anomaly_distribution"]:

        print(
            f"{item['anomaly_type']} | "
            f"{item['severity']} | "
            f"{item['total']:,}"
        )

    print(f"\nTotal alerts: {report['total_alerts']:,}")


# ==========================================================
# 6. POINT D'ENTREE
# ==========================================================

if __name__ == "__main__":

    report = evaluate_anomalies()

    print_report(report)

    save_report(report)
