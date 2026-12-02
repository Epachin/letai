"""Единая PostgreSQL-БД для микросервисов SkyWay."""
from contextlib import contextmanager
from datetime import datetime, timezone
import psycopg
from psycopg.rows import dict_row

from .catalog import HOTELS
from .config import DATABASE_URL


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10)


@contextmanager
def reading():
    con = connect()
    try:
        yield con
    finally:
        con.close()


@contextmanager
def transaction():
    con = connect()
    try:
        with con.transaction():
            yield con
    finally:
        con.close()


def rows(cursor):
    return cursor.fetchall()


def init():
    schema = [
        "CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, display_name TEXT NOT NULL, email TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS flight_offers (id TEXT PRIMARY KEY, origin TEXT NOT NULL, destination TEXT NOT NULL, airline TEXT NOT NULL, departure TEXT NOT NULL, arrival TEXT NOT NULL, duration_min INTEGER NOT NULL, price INTEGER NOT NULL, currency TEXT NOT NULL, demo BOOLEAN NOT NULL DEFAULT FALSE)",
        "CREATE TABLE IF NOT EXISTS hotels (id TEXT PRIMARY KEY, city TEXT NOT NULL, name TEXT NOT NULL, district TEXT NOT NULL, rating DOUBLE PRECISION NOT NULL, nightly_price INTEGER NOT NULL, amenities TEXT NOT NULL, description TEXT NOT NULL, address TEXT NOT NULL DEFAULT '', website TEXT NOT NULL DEFAULT '')",
"ALTER TABLE hotels ADD COLUMN IF NOT EXISTS address TEXT NOT NULL DEFAULT ''",
"ALTER TABLE hotels ADD COLUMN IF NOT EXISTS website TEXT NOT NULL DEFAULT ''",
        "CREATE TABLE IF NOT EXISTS flight_bookings (id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), offer_id TEXT NOT NULL REFERENCES flight_offers(id), first_name TEXT NOT NULL, last_name TEXT NOT NULL, birth_date TEXT NOT NULL, passport_mask TEXT NOT NULL, passport_country TEXT NOT NULL, email TEXT NOT NULL, price INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending_payment', created_at TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS hotel_bookings (id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), hotel_id TEXT NOT NULL REFERENCES hotels(id), guest_name TEXT NOT NULL, email TEXT NOT NULL, check_in TEXT NOT NULL, check_out TEXT NOT NULL, guests INTEGER NOT NULL, price INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending_payment', created_at TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS payments (id TEXT PRIMARY KEY, booking_kind TEXT NOT NULL, booking_id TEXT NOT NULL, user_id TEXT NOT NULL, amount INTEGER NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(booking_kind, booking_id))",
        "CREATE TABLE IF NOT EXISTS email_outbox (id BIGSERIAL PRIMARY KEY, payment_id TEXT UNIQUE NOT NULL, recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued', error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)",
    ]
    with transaction() as con:
        for statement in schema:
            con.execute(statement)
        with con.cursor() as cur:
            cur.executemany("INSERT INTO hotels (id,city,name,district,rating,nightly_price,amenities,description,address,website) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING", HOTELS)



def upsert_user(con, user_id, display_name, email):
    con.execute("""INSERT INTO users(id,display_name,email) VALUES (%s,%s,%s)
        ON CONFLICT(id) DO UPDATE SET display_name=excluded.display_name,
        email=excluded.email""", (user_id, display_name, email))
