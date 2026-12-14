from pathlib import Path
import pyarrow.parquet as pq

DATA_DIR = Path(__file__).resolve().parents[1] / "data/sources/recbench/small"

for file in sorted(DATA_DIR.rglob("*.parquet")):

    parquet_file = pq.ParquetFile(file)

    print("\n" + "=" * 60)
    print("Table :", file.parent.name)
    print("Nombre de lignes :", parquet_file.metadata.num_rows)
    print("Nombre de colonnes :", parquet_file.metadata.num_columns)
    print("Schema :")
    print(parquet_file.schema_arrow)