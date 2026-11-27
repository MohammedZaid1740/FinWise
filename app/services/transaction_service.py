
import csv

from app.database import get_connection


def import_transactions(csv_path):
    transactions = []

    # Read the CSV file
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        required_columns = {"date", "description", "amount", "type"}

        if not reader.fieldnames or not required_columns.issubset(
            {name.strip().lower() for name in reader.fieldnames}
        ):
            raise ValueError(
                "CSV must contain: date, description, amount, type"
            )

        for row_number, row in enumerate(reader, start=2):
            try:
                # Read values safely
                normalized_row = {
                    key.strip().lower(): value
                    for key, value in row.items()
                    if key is not None
                }

                date = normalized_row["date"].strip()
                description = normalized_row["description"].strip()
                amount = abs(float(normalized_row["amount"]))
                transaction_type = normalized_row["type"].strip().lower()

                category = normalized_row.get(
                    "category", "Uncategorized"
                ).strip()

                if not date or not description or amount == 0:
                    raise ValueError("Missing or invalid transaction details")

                if transaction_type in ["debit", "expense"]:
                    transaction_type = "expense"
                elif transaction_type in ["credit", "income"]:
                    transaction_type = "income"
                else:
                    raise ValueError("Invalid transaction type")

                transactions.append((
                    date,
                    description,
                    amount,
                    transaction_type,
                    category or "Uncategorized"
                ))

            except (ValueError, TypeError, KeyError) as error:
                raise ValueError(
                    f"Invalid data on CSV row {row_number}: {error}"
                )

    # Save transactions to database
    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Prevent duplicate transactions
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS unique_transaction
            ON transactions (
                date,
                description,
                amount,
                transaction_type,
                category
            )
        """)

        cursor.executemany("""
            INSERT OR IGNORE INTO transactions
            (date, description, amount, transaction_type, category)
            VALUES (?, ?, ?, ?, ?)
        """, transactions)

        imported_count = cursor.rowcount

        connection.commit()

    finally:
        connection.close()

    return imported_count
