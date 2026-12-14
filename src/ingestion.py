from pathlib import Path
from time import perf_counter

import pyarrow.parquet as pq
from psycopg import sql

from src.database import get_connection


ROOT_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT_DIR / "data/sources/recbench/small"

TABLES = [
    "ledger",
    "settlement_lines",
    "payouts",
    "bank_statements"
]

BATCH_SIZE = 50_000
def load_table(conn, table, schema="source"):

    file_path = DATA_DIR / table / "part-0000.parquet"

    parquet_file = pq.ParquetFile(file_path)

    columns = parquet_file.schema_arrow.names
    expected_rows = parquet_file.metadata.num_rows

    table_name = sql.Identifier(schema, table)

    copy_query = sql.SQL(
        "COPY {} ({}) FROM STDIN"
    ).format(
        table_name,
        sql.SQL(", ").join(
            sql.Identifier(col) for col in columns
        )
    )

    start = perf_counter()
    loaded_rows = 0

    with conn.cursor() as cursor:

        cursor.execute(
            sql.SQL("TRUNCATE TABLE {}").format(table_name)
        )

        with cursor.copy(copy_query) as copy:

            for batch in parquet_file.iter_batches(
                batch_size=BATCH_SIZE
            ):

                for row in batch.to_pylist():

                    values = tuple(
                        row[col] for col in columns
                    )

                    copy.write_row(values)

                    loaded_rows += 1

        cursor.execute(
            sql.SQL("SELECT COUNT(*) FROM {}").format(
                table_name
            )
        )

        actual_rows = cursor.fetchone()[0]

        if actual_rows != expected_rows:
            raise ValueError(
                f"Nombre de lignes incorrect : {table}"
            )

    duration = perf_counter() - start

    print(
        f"{table} : {loaded_rows:,} lignes "
        f"importées en {duration:.2f} secondes"
    )
def run_ingestion():

    start = perf_counter()

    print("Démarrage de l'ingestion...\n")

    with get_connection() as conn:

        for table in TABLES:
            load_table(conn, table)

    duration = perf_counter() - start

    print("\nIngestion terminée avec succès.")
    print(f"Durée totale : {duration:.2f} secondes")


if __name__ == "__main__":
    run_ingestion()
