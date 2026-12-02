"""Микросервис №1: поиск рейсов + мои авиабронирования."""
from datetime import date
from uuid import uuid4

from common import config
from common.catalog import CITIES, demo_flights
from common.db import now, reading, rows, transaction, upsert_user
from common.validation import InputError, email, name, parse_day, passport_mask, require
from services.flight_provider import search_prices


class FlightService:
    def handle(self, request):
        action = request.get("action")
        if action == "search":
            origin = require(request.get("origin"), "откуда", 3).upper()
            destination = require(request.get("destination"), "куда", 3).upper()
            if origin not in CITIES or destination not in CITIES or origin == destination:
                raise InputError("Выберите два разных города из списка")
            day = parse_day(request.get("date")).isoformat()
            using_api = bool(config.TRAVELPAYOUTS_TOKEN)
            offers = (search_prices(origin, destination, day, config.TRAVELPAYOUTS_TOKEN)
                      if using_api else demo_flights(origin, destination, day))
            with transaction() as con:
                con.cursor().executemany("""INSERT INTO flight_offers
                    (id,origin,destination,airline,departure,arrival,duration_min,price,currency,demo)
                    VALUES (%(id)s,%(origin)s,%(destination)s,%(airline)s,%(departure)s,%(arrival)s,%(duration_min)s,%(price)s,%(currency)s,%(demo)s) ON CONFLICT (id) DO NOTHING""", offers)
            return {"status": "ok", "flights": offers, "demo": not using_api,
                    "source": "travelpayouts" if using_api else "local"}

        if action == "book":
            user_id = require(request.get("user_id"), "пользователь", 80)
            offer_id = require(request.get("flight_id"), "рейс", 80)
            first_name = name(request.get("first_name"), "имя")
            last_name = name(request.get("last_name"), "фамилия")
            birth_date = parse_day(request.get("birth_date"), "дата рождения", future=False)
            if not date(1900, 1, 1) <= birth_date < date.today():
                raise InputError("Некорректная дата рождения")
            document = passport_mask(request.get("passport_number"))
            country = require(request.get("passport_country"), "страна выдачи", 60)
            mail = email(request.get("email"))
            booking_id = uuid4().hex[:12].upper()
            with transaction() as con:
                offer = con.execute("SELECT * FROM flight_offers WHERE id=%s", (offer_id,)).fetchone()
                if not offer:
                    raise InputError("Рейс не найден. Выполните поиск заново")
                if offer["departure"][:10] < date.today().isoformat():
                    raise InputError("Нельзя забронировать прошедший рейс")
                upsert_user(con, user_id, f"{first_name} {last_name}", mail)
                con.execute("""INSERT INTO flight_bookings
                    (id,user_id,offer_id,first_name,last_name,birth_date,passport_mask,
                    passport_country,email,price,status,created_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (
                    booking_id, user_id, offer_id, first_name, last_name,
                    birth_date.isoformat(), document, country, mail, offer["price"],
                    "pending_payment", now(),
                ))
            return {"status": "ok", "booking_id": booking_id, "price": offer["price"], "demo": True}

        if action == "list":
            user_id = require(request.get("user_id"), "пользователь", 80)
            with reading() as con:
                bookings = rows(con.execute("""SELECT b.id, b.email, b.first_name, b.last_name,
                    b.passport_mask, b.price, b.status, b.created_at, o.airline,
                    o.origin, o.destination, o.departure, o.arrival
                    FROM flight_bookings b JOIN flight_offers o ON b.offer_id=o.id
                    WHERE b.user_id=%s ORDER BY b.created_at DESC""", (user_id,)))
            return {"status": "ok", "bookings": bookings}

        if action == "cancel":
            user_id = require(request.get("user_id"), "пользователь", 80)
            booking_id = require(request.get("booking_id"), "номер брони", 40)
            with transaction() as con:
                row = con.execute("SELECT status FROM flight_bookings WHERE id=%s AND user_id=%s",
                                  (booking_id, user_id)).fetchone()
                if not row:
                    raise InputError("Бронь не найдена")
                if row["status"] == "cancelled":
                    return {"status": "ok", "booking_id": booking_id}
                con.execute("UPDATE flight_bookings SET status='cancelled' WHERE id=%s", (booking_id,))
                con.execute("UPDATE payments SET status='refunded_demo' WHERE booking_kind='flight' AND booking_id=%s", (booking_id,))
            return {"status": "ok", "booking_id": booking_id, "refund_demo": True}

        raise InputError("Неизвестное действие микросервиса авиабилетов")
