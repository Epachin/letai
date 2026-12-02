"""Copy existing SkyWay SQLite records into PostgreSQL (safe to rerun: conflicts are skipped)."""
import os
import sqlite3
from pathlib import Path

import psycopg
from common.config import DATABASE_URL
from common.db import init

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SQLITE_PATH = Path(os.getenv("SQLITE_SOURCE", PROJECT_ROOT / "data" / "travel.sqlite3"))

TABLE_COLUMNS = {
    "users": "id,display_name,email",
    "hotels": "id,city,name,district,rating,nightly_price,amenities,description",
    "flight_offers": "id,origin,destination,airline,departure,arrival,duration_min,price,currency,demo",
    "flight_bookings": "id,user_id,offer_id,first_name,last_name,birth_date,passport_mask,passport_country,email,price,status,created_at",
    "hotel_bookings": "id,user_id,hotel_id,guest_name,email,check_in,check_out,guests,price,status,created_at",
    "payments": "id,booking_kind,booking_id,user_id,amount,status,created_at",
    "email_outbox": "id,payment_id,recipient,subject,body,status,error,created_at",
}



def main():
    if not SQLITE_PATH.exists():
        raise SystemExit(f"SQLite source file not found: {SQLITE_PATH}")
    init()
    src = sqlite3.connect(str(SQLITE_PATH))
    src.row_factory = sqlite3.Row
    dst = psycopg.connect(DATABASE_URL)
    try:
        with dst.transaction():
            for table, columns in TABLE_COLUMNS.items():
                records = src.execute(f"SELECT {columns} FROM {table}").fetchall()
                if not records:
                    print(f"{table}: 0 rows")
                    continue
                col_names = columns.split(",")
                placeholders = ",".join(["%s"] * len(col_names))
                sql = f"INSERT INTO {table} ({columns}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
                with dst.cursor() as cur:
                    cur.executemany(sql, [tuple(record[c] for c in col_names) for record in records])
                print(f"{table}: copied {len(records)} row(s) (existing duplicate keys skipped)")
            dst.execute("SELECT setval(pg_get_serial_sequence('email_outbox','id'), COALESCE((SELECT MAX(id) FROM email_outbox), 1), (SELECT MAX(id) IS NOT NULL FROM email_outbox))")
        print("Migration completed.")
    finally:
        src.close()
        dst.close()


if __name__ == "__main__":
    main()
