
from time import perf_counter
import argparse

from src.ingestion import run_ingestion
from src.data_quality import run_quality_checks
from src.reconciliation import run_reconciliation
from src.payout_reconstruction import run_reconstruction
from src.settlement_reconciliation import run_settlement_reconciliation
from src.ledger_reconciliation import run_ledger_reconciliation
from src.anomaly_detection import run_anomaly_detection
from src.ingest_evaluation import run_evaluation_ingestion

from src import evaluation
from src import reconstruction_evaluation
from src import settlement_evaluation
from src import ledger_evaluation
from src import anomaly_evaluation


# ==========================================================
# 1. EXECUTION D'UNE ETAPE
# ==========================================================

def run_step(name, function):

    print(f"\n{'=' * 50}")
    print(name)
    print("=" * 50)

    start = perf_counter()

    try:
        result = function()

    except Exception as error:

        print(f"FAILED: {name}")
        print(error)
        raise

    duration = perf_counter() - start

    print(f"SUCCESS - {duration:.2f}s")

    return result


# ==========================================================
# 2. EVALUATION ET GENERATION DES RAPPORTS
# ==========================================================

def run_evaluations():

    evaluations = [
        (
            "Bank reconciliation evaluation",
            evaluation,
            evaluation.evaluate_bank_reconciliation
        ),
        (
            "Payout reconstruction evaluation",
            reconstruction_evaluation,
            reconstruction_evaluation.evaluate_reconstruction
        ),
        (
            "Settlement reconciliation evaluation",
            settlement_evaluation,
            settlement_evaluation.evaluate_settlement_reconciliation
        ),
        (
            "Ledger reconciliation evaluation",
            ledger_evaluation,
            ledger_evaluation.evaluate_ledger_reconciliation
        ),
        (
            "Anomaly evaluation",
            anomaly_evaluation,
            anomaly_evaluation.evaluate_anomalies
        )
    ]

    for name, module, evaluate_function in evaluations:

        report = run_step(name, evaluate_function)

        module.print_report(report)
        module.save_report(report)


# ==========================================================
# 3. PIPELINE GLOBAL
# ==========================================================

def run_pipeline(skip_ingestion=False):

    start = perf_counter()

    print("\n=== FINANCIAL CLOSE PIPELINE ===")

    if not skip_ingestion:

        run_step(
            "01 - Business data ingestion",
            run_ingestion
        )

        run_step(
            "02 - Evaluation data ingestion",
            run_evaluation_ingestion
        )

    else:

        print("\nIngestion skipped: using existing data.")

    run_step(
        "03 - Data quality checks",
        run_quality_checks
    )

    run_step(
        "04 - Bank reconciliation",
        run_reconciliation
    )

    run_step(
        "05 - Payout reconstruction",
        run_reconstruction
    )

    run_step(
        "06 - Settlement reconciliation",
        run_settlement_reconciliation
    )

    run_step(
        "07 - Ledger reconciliation",
        run_ledger_reconciliation
    )

    run_step(
        "08 - Anomaly detection",
        run_anomaly_detection
    )

    run_step(
        "09 - Evaluations and reports",
        run_evaluations
    )

    duration = perf_counter() - start

    print("\n=== PIPELINE COMPLETED ===")
    print(f"Total duration: {duration:.2f}s")


# ==========================================================
# 4. POINT D'ENTREE
# ==========================================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Financial Close Data Pipeline"
    )

    parser.add_argument(
        "--skip-ingestion",
        action="store_true",
        help="Reuse data already loaded into PostgreSQL"
    )

    args = parser.parse_args()

    run_pipeline(
        skip_ingestion=args.skip_ingestion
    )
