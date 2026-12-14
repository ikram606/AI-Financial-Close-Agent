import pandas as pd
import random
from faker import Faker
from pathlib import Path
from datetime import date

fake = Faker("fr_FR")

random.seed(42)
Faker.seed(42)

N_TRANSACTIONS = 1000

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
def generate_bank_transactions(n=1000):
    transactions = []

    for i in range(1, n + 1):

        transaction_type = random.choice(
            ["credit", "debit"]
        )

        amount = round(random.uniform(100, 50000), 2)

        if transaction_type == "debit":
            amount = -amount

        transactions.append({
            "transaction_id": f"TX{i:05d}",
            "date": fake.date_between(
                start_date=date(2026, 11, 1),
                end_date=date(2026, 11, 30)
            ),
            "amount": amount,
            "currency": "MAD",
            "transaction_type": transaction_type,
            "description": fake.company()
        })

    return pd.DataFrame(transactions)
if __name__ == "__main__":

    bank_df = generate_bank_transactions(N_TRANSACTIONS)

    bank_df.to_csv(
        RAW_DIR / "bank_transactions.csv",
        index=False
    )

    print(bank_df.head())
    print("Nombre de transactions :", len(bank_df))