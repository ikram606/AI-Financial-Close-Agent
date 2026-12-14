from pathlib import Path
import pandas as pd

DATA_DIR = (
    Path(__file__).resolve().parents[1]
    / "data/sources/recbench/small"
)

tables = {
    "ledger": "txn_id",
    "settlement_lines": "line_id",
    "payouts": "payout_id",
    "bank_statements": "stmt_line_id"
}
for table, primary_key in tables.items():

    df = pd.read_parquet(DATA_DIR / table)

    print("\n" + "=" * 60)
    print("TABLE :", table)

    print("\nDimensions :", df.shape)

    print("\nAperçu :")
    print(df.head(3).to_string(index=False))

    print("\nValeurs manquantes :")
    print(df.isna().sum())

    print("\nDoublons complets :", df.duplicated().sum())

    print("\nClés dupliquées :",
          df[primary_key].duplicated().sum())

    print("\nClés manquantes :",
          df[primary_key].isna().sum())

    del df
label_columns = {
    "labels_ledger": ["match_type", "ref_scenario", "is_matchable"],
    "labels_processor": ["role"],
    "labels_payout": ["level", "is_matchable"],
    "labels_bank": ["match_type", "is_matchable"]
}

for table, columns in label_columns.items():

    df = pd.read_parquet(
        DATA_DIR / table,
        columns=columns
    )

    print("\n" + "=" * 60)
    print("LABELS :", table)

    for column in columns:
        print("\nDistribution :", column)
        print(df[column].value_counts(dropna=False))

    del df