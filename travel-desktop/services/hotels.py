"""Микросервис №2: поиск и бронирование отелей."""
from uuid import uuid4

from common.db import now, reading, rows, transaction, upsert_user
from common.validation import InputError, email, name, parse_day, positive_int, require


class HotelService:
    def handle(self, request):
        action = request.get("action")
        if action == "cities":
            with reading() as con:
                cities = [r["city"] for r in con.execute("SELECT DISTINCT city FROM hotels ORDER BY city")]
            return {"status": "ok", "cities": cities}

        if action == "search":
            city = require(request.get("city"), "город", 80)
            check_in = parse_day(request.get("check_in"), "заезд")
            check_out = parse_day(request.get("check_out"), "выезд")
            nights = (check_out - check_in).days
            if not 1 <= nights <= 30:
                raise InputError("Выберите срок проживания от 1 до 30 ночей")
            guests = positive_int(request.get("guests", 1), "гостей", 4)
            with reading() as con:
                hotels = rows(con.execute("SELECT * FROM hotels WHERE city=%s ORDER BY rating DESC, nightly_price", (city,)))
            for hotel in hotels:
                hotel["total_price"] = hotel["nightly_price"] * nights
                hotel["nights"] = nights
                hotel["demo"] = True
            return {"status": "ok", "hotels": hotels, "guests": guests, "demo": True}

        if action == "book":
            user_id = require(request.get("user_id"), "пользователь", 80)
            hotel_id = require(request.get("hotel_id"), "отель", 50)
            guest_name = name(request.get("guest_name"), "имя гостя")
            mail = email(request.get("email"))
            guests = positive_int(request.get("guests", 1), "гостей", 4)
            check_in = parse_day(request.get("check_in"), "заезд")
            check_out = parse_day(request.get("check_out"), "выезд")
            nights = (check_out - check_in).days
            if not 1 <= nights <= 30:
                raise InputError("Выберите срок проживания от 1 до 30 ночей")
            booking_id = uuid4().hex[:12].upper()
            with transaction() as con:
                hotel = con.execute("SELECT * FROM hotels WHERE id=%s", (hotel_id,)).fetchone()
                if not hotel:
                    raise InputError("Отель не найден")
                total = hotel["nightly_price"] * nights
                upsert_user(con, user_id, guest_name, mail)
                con.execute("""INSERT INTO hotel_bookings
                    (id,user_id,hotel_id,guest_name,email,check_in,check_out,guests,price,status,created_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (
                    booking_id, user_id, hotel_id, guest_name, mail,
                    check_in.isoformat(), check_out.isoformat(), guests, total,
                    "pending_payment", now(),
                ))
            return {"status": "ok", "booking_id": booking_id, "price": total, "demo": True}

        if action == "list":
            user_id = require(request.get("user_id"), "пользователь", 80)
            with reading() as con:
                bookings = rows(con.execute("""SELECT b.id, b.guest_name, b.email,
                    b.check_in,b.check_out,b.guests,b.price,b.status,b.created_at,
                    h.name AS hotel_name,h.city,h.rating
                    FROM hotel_bookings b JOIN hotels h ON b.hotel_id=h.id
                    WHERE b.user_id=%s ORDER BY b.created_at DESC""", (user_id,)))
            return {"status": "ok", "bookings": bookings}

        if action == "cancel":
            user_id = require(request.get("user_id"), "пользователь", 80)
            booking_id = require(request.get("booking_id"), "номер брони", 40)
            with transaction() as con:
                row = con.execute("SELECT status FROM hotel_bookings WHERE id=%s AND user_id=%s",
                                  (booking_id, user_id)).fetchone()
                if not row:
                    raise InputError("Бронь не найдена")
                if row["status"] == "cancelled":
                    return {"status": "ok", "booking_id": booking_id}
                con.execute("UPDATE hotel_bookings SET status='cancelled' WHERE id=%s", (booking_id,))
                con.execute("UPDATE payments SET status='refunded_demo' WHERE booking_kind='hotel' AND booking_id=%s", (booking_id,))
            return {"status": "ok", "booking_id": booking_id, "refund_demo": True}

        raise InputError("Неизвестное действие микросервиса отелей")
