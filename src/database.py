import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

# Charger les variables d'environnement
ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")


def get_connection():
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST"),
        port=os.getenv("POSTGRES_PORT"),
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD")
    )


def test_connection():
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT current_database(),
                       current_user,
                       version();
            """)

            result = cursor.fetchone()

            print("Connexion réussie !")
            print("Base de données :", result[0])
            print("Utilisateur :", result[1])
            print("Version :", result[2])


if __name__ == "__main__":
    test_connection()