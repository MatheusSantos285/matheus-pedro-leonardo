"""Criação e população inicial do banco SQLite usando apenas a biblioteca padrão.

Nota (TP2 — Questão 2): este script substitui o uso de SQLModel/Session por
`sqlite3` puro. O schema DDL abaixo é idêntico ao gerado pelos modelos
SQLModel (`user` e `predictionrecord`) para que as rotas continuem usando o ORM.
"""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from security.config import ADMIN_PASSWORD, ADMIN_USERNAME
from security.hash_password import HashPassword

# independente do diretório de onde o script é executado
DB_PATH = Path(__file__).resolve().parent / "database.db"

CREATE_TABLES_SQL = (
    """
    CREATE TABLE IF NOT EXISTS user (
        id INTEGER NOT NULL,
        username VARCHAR NOT NULL,
        hashed_password VARCHAR NOT NULL,
        role VARCHAR NOT NULL,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS predictionrecord (
        id INTEGER NOT NULL,
        owner_id INTEGER NOT NULL,
        input_text VARCHAR NOT NULL,
        customer_age INTEGER NOT NULL,
        customer_gender VARCHAR NOT NULL,
        ticket_priority VARCHAR NOT NULL,
        ticket_channel VARCHAR NOT NULL,
        product_purchased VARCHAR NOT NULL,
        predicted_intent VARCHAR NOT NULL,
        confidence FLOAT NOT NULL,
        created_at VARCHAR NOT NULL,
        PRIMARY KEY (id),
        FOREIGN KEY(owner_id) REFERENCES user (id)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_predictionrecord_owner_id
        ON predictionrecord (owner_id)
    """,
)


def seed_database(db_path: Path = DB_PATH) -> None:
    """Cria as tabelas (se necessário) e insere dados iniciais de forma idempotente."""
    conn = sqlite3.connect(str(db_path))
    try:
        cursor = conn.cursor()

        # Habilita integridade referencial (FK owner_id -> user.id)
        cursor.execute("PRAGMA foreign_keys = ON")

        for ddl in CREATE_TABLES_SQL:
            cursor.execute(ddl)

        # Evita duplicação em re-execuções do script/startup
        cursor.execute("SELECT 1 FROM user LIMIT 1")
        if cursor.fetchone() is None:
            print("Populando o banco de dados...")

            # 1. Inserção parametrizada dos usuários
            cursor.execute(
                "INSERT INTO user (username, hashed_password, role) VALUES (?, ?, ?)",
                (
                    ADMIN_USERNAME,
                    HashPassword.hash_password(ADMIN_PASSWORD),
                    "admin",
                ),
            )
            admin_id = cursor.lastrowid

            cursor.execute(
                "INSERT INTO user (username, hashed_password, role) VALUES (?, ?, ?)",
                (
                    "analyst_01",
                    HashPassword.hash_password("hashed_senha_segura"),
                    "user",
                ),
            )
            analyst_id = cursor.lastrowid

            # 2. Inserção parametrizada das predições com donos distintos
            predictions = (
                (
                    admin_id,
                    "Minha fatura veio duplicada.",
                    30,
                    "Female",
                    "High",
                    "Email",
                    "iPhone",
                    "Billing inquiry",
                    0.96,
                ),
                (
                    analyst_id,
                    "O produto quebrou no primeiro dia.",
                    45,
                    "Male",
                    "Critical",
                    "Chat",
                    "GoPro Hero",
                    "Technical issue",
                    0.98,
                ),
            )

            cursor.executemany(
                """
                INSERT INTO predictionrecord (
                    owner_id, input_text, customer_age, customer_gender,
                    ticket_priority, ticket_channel, product_purchased,
                    predicted_intent, confidence, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (*pred, datetime.now(timezone.utc).isoformat())
                    for pred in predictions
                ],
            )

            conn.commit()
            print("Usuários e predições inseridos com sucesso!")
        else:
            conn.commit()
            print("Banco de dados já populado.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_database()
