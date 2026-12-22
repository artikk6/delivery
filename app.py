import os
from decimal import Decimal, InvalidOperation
from functools import wraps

import mysql.connector
from flask import Flask, jsonify, render_template, request, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

from database import get_connection

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")


def execute(sql, params=(), fetch=False, one=False):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(sql, params)

        if fetch:
            if one:
                return cursor.fetchone()
            return cursor.fetchall()

        connection.commit()
        return cursor.lastrowid

    finally:
        cursor.close()
        connection.close()


def api_login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Необходима авторизация"}), 401

        return func(*args, **kwargs)

    return wrapper


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Необходима авторизация"}), 401

        if session.get("role") != "admin":
            return jsonify({"error": "Недостаточно прав"}), 403

        return func(*args, **kwargs)

    return wrapper


def get_data():
    return request.get_json(silent=True) or {}


def get_order(order_id):
    return execute(
        """
        SELECT
            o.id,
            o.c_client_id,
            o.c_courier_id,
            o.c_address,
            o.c_order_date,
            o.c_delivery_price,
            o.c_comment,
            o.c_status,
            cl.c_full_name AS client_name,
            cl.c_phone AS client_phone,
            co.c_full_name AS courier_name
        FROM t_order o
        JOIN t_client cl ON cl.id = o.c_client_id
        LEFT JOIN t_courier co ON co.id = o.c_courier_id
        WHERE o.id = %s
        """,
        (order_id,),
        fetch=True,
        one=True
    )


def update_courier_status(cursor, courier_id):
    if courier_id is None:
        return

    cursor.execute(
        """
        SELECT COUNT(*) AS total
        FROM t_order
        WHERE c_courier_id = %s
        AND c_status IN ('назначен курьер', 'в пути')
        """,
        (courier_id,)
    )

    active = cursor.fetchone()["total"]

    cursor.execute(
        """
        UPDATE t_courier
        SET c_status = CASE
            WHEN c_status = 'не работает' THEN 'не работает'
            WHEN %s > 0 THEN 'занят'
            ELSE 'свободен'
        END
        WHERE id = %s
        """,
        (active, courier_id)
    )


@app.route("/")
def index():
    if "user_id" not in session:
        return redirect(url_for("login_page"))

    return render_template(
        "index.html",
        username=session["username"],
        role=session["role"]
    )


@app.route("/login")
def login_page():
    if "user_id" in session:
        return redirect(url_for("index"))

    return render_template("login.html")


@app.post("/api/login")
def login():
    data = get_data()

    user = execute(
        """
        SELECT *
        FROM t_user
        WHERE c_username = %s
        """,
        (data.get("username", ""),),
        fetch=True,
        one=True
    )

    if not user or not check_password_hash(
        user["c_password"],
        data.get("password", "")
    ):
        return jsonify({"error": "Неверный логин или пароль"}), 401

    session["user_id"] = user["id"]
    session["username"] = user["c_username"]
    session["role"] = user["c_role"]

    return jsonify({
        "message": "Успешный вход",
        "role": user["c_role"]
    })


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"message": "Вы вышли из системы"})


@app.get("/api/me")
@api_login_required
def me():
    return jsonify({
        "username": session["username"],
        "role": session["role"]
    })


@app.get("/api/clients")
@api_login_required
def clients():
    search = request.args.get("search", "")

    result = execute(
        """
        SELECT *
        FROM t_client
        WHERE c_full_name LIKE %s OR c_phone LIKE %s
        ORDER BY id DESC
        """,
        (f"%{search}%", f"%{search}%"),
        fetch=True
    )

    return jsonify(result)


@app.post("/api/clients")
@api_login_required
def add_client():
    data = get_data()

    if not data.get("full_name") or not data.get("phone"):
        return jsonify({"error": "Укажите ФИО и телефон"}), 400

    client_id = execute(
        """
        INSERT INTO t_client (c_full_name, c_phone, c_email)
        VALUES (%s, %s, %s)
        """,
        (
            data["full_name"],
            data["phone"],
            data.get("email")
        )
    )

    return jsonify({"id": client_id, "message": "Клиент добавлен"}), 201


@app.put("/api/clients/<int:client_id>")
@api_login_required
def edit_client(client_id):
    data = get_data()

    if not data.get("full_name") or not data.get("phone"):
        return jsonify({"error": "Укажите ФИО и телефон"}), 400

    execute(
        """
        UPDATE t_client
        SET c_full_name = %s,
            c_phone = %s,
            c_email = %s
        WHERE id = %s
        """,
        (
            data["full_name"],
            data["phone"],
            data.get("email"),
            client_id
        )
    )

    return jsonify({"message": "Данные клиента обновлены"})


@app.get("/api/couriers")
@api_login_required
def couriers():
    result = execute(
        "SELECT * FROM t_courier ORDER BY id DESC",
        fetch=True
    )

    return jsonify(result)


@app.post("/api/couriers")
@api_login_required
def add_courier():
    data = get_data()

    if not data.get("full_name") or not data.get("phone"):
        return jsonify({"error": "Укажите ФИО и телефон"}), 400

    status = data.get("status", "свободен")

    if status not in ("свободен", "занят", "не работает"):
        return jsonify({"error": "Неверный статус"}), 400

    courier_id = execute(
        """
        INSERT INTO t_courier (c_full_name, c_phone, c_status)
        VALUES (%s, %s, %s)
        """,
        (data["full_name"], data["phone"], status)
    )

    return jsonify({"id": courier_id, "message": "Курьер добавлен"}), 201


@app.put("/api/couriers/<int:courier_id>")
@api_login_required
def edit_courier(courier_id):
    data = get_data()

    if not data.get("full_name") or not data.get("phone"):
        return jsonify({"error": "Укажите ФИО и телефон"}), 400

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT c_status FROM t_courier WHERE id = %s",
            (courier_id,)
        )
        courier = cursor.fetchone()

        if not courier:
            return jsonify({"error": "Курьер не найден"}), 404

        status = data.get("status", courier["c_status"])

        if status not in ("свободен", "занят", "не работает"):
            return jsonify({"error": "Неверный статус"}), 400

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM t_order
            WHERE c_courier_id = %s
            AND c_status IN ('назначен курьер', 'в пути')
            """,
            (courier_id,)
        )

        active = cursor.fetchone()["total"]

        if status == "свободен" and active > 0:
            return jsonify({"error": "У курьера есть активные доставки"}), 400

        cursor.execute(
            """
            UPDATE t_courier
            SET c_full_name = %s,
                c_phone = %s,
                c_status = %s
            WHERE id = %s
            """,
            (data["full_name"], data["phone"], status, courier_id)
        )

        connection.commit()

    finally:
        cursor.close()
        connection.close()

    return jsonify({"message": "Данные курьера обновлены"})


@app.get("/api/orders")
@api_login_required
def orders():
    status = request.args.get("status", "")
    search = request.args.get("search", "")

    sql = """
        SELECT
            o.id,
            o.c_client_id,
            o.c_courier_id,
            o.c_address,
            o.c_order_date,
            o.c_delivery_price,
            o.c_comment,
            o.c_status,
            cl.c_full_name AS client_name,
            cl.c_phone AS client_phone,
            co.c_full_name AS courier_name
        FROM t_order o
        JOIN t_client cl ON cl.id = o.c_client_id
        LEFT JOIN t_courier co ON co.id = o.c_courier_id
        WHERE CAST(o.id AS CHAR) LIKE %s
    """

    params = [f"%{search}%"]

    if status:
        sql += " AND o.c_status = %s"
        params.append(status)

    sql += " ORDER BY o.id DESC"

    return jsonify(execute(sql, tuple(params), fetch=True))


@app.get("/api/orders/<int:order_id>")
@api_login_required
def order_detail(order_id):
    order = get_order(order_id)

    if not order:
        return jsonify({"error": "Заказ не найден"}), 404

    return jsonify(order)


@app.post("/api/orders")
@api_login_required
def add_order():
    data = get_data()

    required = [
        "client_id",
        "address",
        "delivery_price"
    ]

    if any(data.get(field) in (None, "") for field in required):
        return jsonify({"error": "Заполните обязательные поля"}), 400

    try:
        price = Decimal(str(data["delivery_price"]))
        if price < 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        return jsonify({"error": "Некорректная стоимость доставки"}), 400

    client = execute(
        "SELECT id FROM t_client WHERE id = %s",
        (data["client_id"],),
        fetch=True,
        one=True
    )

    if not client:
        return jsonify({"error": "Клиент не найден"}), 404

    order_id = execute(
        """
        INSERT INTO t_order (
            c_client_id,
            c_address,
            c_delivery_price,
            c_comment
        )
        VALUES (%s, %s, %s, %s)
        """,
        (
            data["client_id"],
            data["address"],
            price,
            data.get("comment", "")
        )
    )

    return jsonify({
        "id": order_id,
        "message": "Заказ создан"
    }), 201


@app.put("/api/orders/<int:order_id>")
@api_login_required
def edit_order(order_id):
    data = get_data()
    order = get_order(order_id)

    if not order:
        return jsonify({"error": "Заказ не найден"}), 404

    if order["c_status"] in ("доставлен", "отменён"):
        return jsonify({"error": "Нельзя редактировать завершённый заказ"}), 400

    client_id = data.get("client_id", order["c_client_id"])
    address = data.get("address", order["c_address"])
    comment = data.get("comment", order["c_comment"])
    price = data.get("delivery_price", order["c_delivery_price"])

    try:
        price = Decimal(str(price))
        if price < 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        return jsonify({"error": "Некорректная стоимость"}), 400

    execute(
        """
        UPDATE t_order
        SET c_client_id = %s,
            c_address = %s,
            c_delivery_price = %s,
            c_comment = %s
        WHERE id = %s
        """,
        (client_id, address, price, comment, order_id)
    )

    return jsonify({"message": "Заказ обновлён"})


@app.post("/api/orders/<int:order_id>/assign")
@api_login_required
def assign_courier(order_id):
    data = get_data()
    courier_id = data.get("courier_id")

    if not courier_id:
        return jsonify({"error": "Выберите курьера"}), 400

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        connection.start_transaction()

        cursor.execute(
            "SELECT * FROM t_order WHERE id = %s FOR UPDATE",
            (order_id,)
        )
        order = cursor.fetchone()

        if not order:
            connection.rollback()
            return jsonify({"error": "Заказ не найден"}), 404

        if order["c_status"] in ("доставлен", "отменён"):
            connection.rollback()
            return jsonify({"error": "Заказ уже завершён"}), 400

        cursor.execute(
            "SELECT * FROM t_courier WHERE id = %s FOR UPDATE",
            (courier_id,)
        )
        courier = cursor.fetchone()

        if not courier:
            connection.rollback()
            return jsonify({"error": "Курьер не найден"}), 404

        if courier["c_status"] != "свободен":
            connection.rollback()
            return jsonify({"error": "Курьер недоступен"}), 400

        old_courier = order["c_courier_id"]

        if old_courier:
            cursor.execute(
                """
                UPDATE t_courier
                SET c_status = 'свободен'
                WHERE id = %s
                AND c_status = 'занят'
                """,
                (old_courier,)
            )

        cursor.execute(
            """
            UPDATE t_courier
            SET c_status = 'занят'
            WHERE id = %s
            """,
            (courier_id,)
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

    return jsonify({"message": "Курьер назначен"})


@app.put("/api/orders/<int:order_id>/status")
@api_login_required
def change_order_status(order_id):
    data = get_data()
    new_status = data.get("status")

    allowed = (
        "новый",
        "назначен курьер",
        "в пути",
        "доставлен",
        "отменён"
    )

    if new_status not in allowed:
        return jsonify({"error": "Неверный статус"}), 400

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        connection.start_transaction()

        cursor.execute(
            "SELECT * FROM t_order WHERE id = %s FOR UPDATE",
            (order_id,)
        )
        order = cursor.fetchone()

        if not order:
            connection.rollback()
            return jsonify({"error": "Заказ не найден"}), 404

        if order["c_status"] in ("доставлен", "отменён"):
            connection.rollback()
            return jsonify({"error": "Заказ уже завершён"}), 400

        if new_status in ("назначен курьер", "в пути") and not order["c_courier_id"]:
            connection.rollback()
            return jsonify({"error": "Сначала назначьте курьера"}), 400

        if new_status == "новый" and order["c_courier_id"]:
            connection.rollback()
            return jsonify({"error": "Сначала снимите назначение курьера"}), 400

        cursor.execute(
            "UPDATE t_order SET c_status = %s WHERE id = %s",
            (new_status, order_id)
        )

        if new_status in ("доставлен", "отменён"):
            if order["c_courier_id"]:
                courier_id = order["c_courier_id"]

                cursor.execute(
                    """
                    UPDATE t_order
                    SET c_courier_id = NULL
                    WHERE id = %s
                    """,
                    (order_id,)
                )

                cursor.execute(
                    """
                    SELECT COUNT(*) AS total
                    FROM t_order
                    WHERE c_courier_id = %s
                    AND c_status IN ('назначен курьер', 'в пути')
                    """,
                    (courier_id,)
                )

                active = cursor.fetchone()["total"]

                cursor.execute(
                    """
                    UPDATE t_courier
                    SET c_status = CASE
                        WHEN c_status = 'не работает' THEN 'не работает'
                        WHEN %s > 0 THEN 'занят'
                        ELSE 'свободен'
                    END
                    WHERE id = %s
                    """,
                    (active, courier_id)
                )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

    return jsonify({"message": "Статус заказа изменён"})


@app.get("/api/deliveries")
@api_login_required
def deliveries():
    courier_id = request.args.get("courier_id", "")
    status = request.args.get("status", "")

    sql = """
        SELECT
            o.id,
            cl.c_full_name AS client_name,
            cl.c_phone AS client_phone,
            o.c_address,
            co.c_full_name AS courier_name,
            o.c_order_date,
            o.c_status,
            o.c_delivery_price
        FROM t_order o
        JOIN t_client cl ON cl.id = o.c_client_id
        LEFT JOIN t_courier co ON co.id = o.c_courier_id
        WHERE 1 = 1
    """

    params = []

    if courier_id:
        sql += " AND o.c_courier_id = %s"
        params.append(courier_id)

    if status:
        sql += " AND o.c_status = %s"
        params.append(status)

    sql += " ORDER BY o.c_order_date DESC"

    return jsonify(execute(sql, tuple(params), fetch=True))


@app.get("/api/users")
@admin_required
def users():
    result = execute(
        """
        SELECT id, c_username, c_role
        FROM t_user
        ORDER BY id DESC
        """,
        fetch=True
    )

    return jsonify(result)


@app.post("/api/users")
@admin_required
def add_user():
    data = get_data()

    username = data.get("username", "").strip()
    password = data.get("password", "")
    role = data.get("role", "employee")

    if not username or not password:
        return jsonify({"error": "Заполните логин и пароль"}), 400

    if role not in ("admin", "employee"):
        return jsonify({"error": "Неверная роль"}), 400

    try:
        user_id = execute(
            """
            INSERT INTO t_user (c_username, c_password, c_role)
            VALUES (%s, %s, %s)
            """,
            (username, generate_password_hash(password), role)
        )
    except mysql.connector.IntegrityError:
        return jsonify({"error": "Такой логин уже существует"}), 400

    return jsonify({"id": user_id, "message": "Пользователь создан"}), 201


@app.delete("/api/users/<int:user_id>")
@admin_required
def delete_user(user_id):
    if user_id == session["user_id"]:
        return jsonify({"error": "Нельзя удалить свою учётную запись"}), 400

    execute(
        "DELETE FROM t_user WHERE id = %s",
        (user_id,)
    )

    return jsonify({"message": "Пользователь удалён"})


@app.route("/api/stats")
@api_login_required
def stats():
    result = execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(c_status = 'новый') AS new_orders,
            SUM(c_status = 'назначен курьер') AS assigned_orders,
            SUM(c_status = 'в пути') AS in_progress,
            SUM(c_status = 'доставлен') AS delivered,
            SUM(c_status = 'отменён') AS cancelled
        FROM t_order
        """,
        fetch=True,
        one=True
    )

    return jsonify(result)


@app.errorhandler(500)
def server_error(error):
    return jsonify({"error": "Внутренняя ошибка сервера"}), 500


if __name__ == "__main__":
    app.run(debug=True)