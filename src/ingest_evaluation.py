
from time import perf_counter

from src.database import get_connection
from src.ingestion import load_table


# ==========================================================
# 1. TABLES D'EVALUATION
# ==========================================================

EVALUATION_TABLES = [
    "truth_payout_bank",
    "labels_payout",
    "labels_bank",
    "truth_line_payout",
    "truth_ledger_processor",
    "labels_ledger",
    "labels_processor"
]


# ==========================================================
# 2. IMPORTATION DES DONNEES D'EVALUATION
# ==========================================================

def run_evaluation_ingestion():

    start = perf_counter()

    print("\n=== EVALUATION DATA INGESTION ===\n")

    with get_connection() as conn:

        for table in EVALUATION_TABLES:

            load_table(
                conn,
                table,
                schema="evaluation"
            )

    elapsed = perf_counter() - start

    print("\nEvaluation ingestion completed successfully.")

    print(f"Total execution time: {elapsed:.2f} seconds")


# ==========================================================
# 3. POINT D'ENTREE
# ==========================================================

if __name__ == "__main__":

    run_evaluation_ingestion()
