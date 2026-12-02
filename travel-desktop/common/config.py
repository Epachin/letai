"""Единые настройки всех процессов SkyWay."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://skyway:skyway_local_only@localhost:5432/skyway")
RABBIT_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBIT_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBIT_USER = os.getenv("RABBITMQ_USER", "guest")
RABBIT_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "guest")
FLIGHTS_QUEUE = "travel.flights.requests"
HOTELS_QUEUE = "travel.hotels.requests"
PAYMENTS_QUEUE = "travel.payments.requests"
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "")
SMTP_SSL = os.getenv("SMTP_SSL", "true" if SMTP_PORT == 465 else "false").lower() == "true"
SMTP_TLS = os.getenv("SMTP_TLS", "false" if SMTP_SSL else "true").lower() == "true"
TRAVELPAYOUTS_TOKEN = os.getenv("TRAVELPAYOUTS_TOKEN", "").strip()
