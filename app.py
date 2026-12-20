import requests
import os
import sqlite3
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "savings.db")
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "change-this-local-development-secret")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY CHECK(id=1), pin_hash TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL CHECK(kind IN ('deposit','withdrawal')),
            amount REAL NOT NULL CHECK(amount > 0),
            note TEXT DEFAULT '',
            created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, target REAL NOT NULL CHECK(target > 0),
            saved REAL NOT NULL DEFAULT 0, created_at TEXT NOT NULL)""")

def is_setup():
    with db() as con:
        return con.execute("SELECT 1 FROM settings WHERE id=1").fetchone() is not None

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def balance():
    with db() as con:
        row = con.execute("""SELECT
            COALESCE(SUM(CASE WHEN kind='deposit' THEN amount ELSE -amount END),0) AS total
            FROM transactions""").fetchone()
    return float(row["total"])

@app.route("/", methods=["GET"])
def index():
    if not is_setup():
        return redirect(url_for("setup"))
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    return redirect(url_for("dashboard"))

@app.route("/setup", methods=["GET", "POST"])
def setup():
    if is_setup():
        return redirect(url_for("login"))
    if request.method == "POST":
        pin = request.form.get("pin", "")
        confirm = request.form.get("confirm_pin", "")
        if len(pin) < 4 or len(pin) > 12 or not pin.isdigit():
            flash("Choose a PIN containing 4–12 digits.", "error")
        elif pin != confirm:
            flash("The PINs do not match.", "error")
        else:
            with db() as con:
                con.execute("INSERT INTO settings (id, pin_hash) VALUES (1, ?)",
                            (generate_password_hash(pin),))
            session["logged_in"] = True
            return redirect(url_for("dashboard"))
    return render_template("setup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if not is_setup():
        return redirect(url_for("setup"))
    if request.method == "POST":
        pin = request.form.get("pin", "")
        with db() as con:
            row = con.execute("SELECT pin_hash FROM settings WHERE id=1").fetchone()
        if row and check_password_hash(row["pin_hash"], pin):
            session["logged_in"] = True
            return redirect(url_for("dashboard"))
        flash("Incorrect PIN. Try again.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

def ensure_pending_payments_table():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS pending_payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                checkout_request_id TEXT UNIQUE,
                merchant_request_id TEXT,
                phone TEXT NOT NULL,
                amount REAL NOT NULL,
                note TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                mpesa_receipt TEXT,
                result_desc TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        con.commit()


@app.route("/dashboard")
@login_required
def dashboard():
    ensure_pending_payments_table()
    with db() as con:
        recent = con.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT 5").fetchall()
        pending_payments = con.execute("SELECT * FROM pending_payments ORDER BY id DESC LIMIT 5").fetchall()
        goals = con.execute("SELECT * FROM goals ORDER BY id DESC").fetchall()
        count = con.execute("SELECT COUNT(*) AS n FROM transactions").fetchone()["n"]
    return render_template("dashboard.html", balance=balance(), recent=recent,
                           pending_payments=pending_payments, goals=goals,
                           transaction_count=count)

@app.route("/transactions")
@login_required
def transactions():
    with db() as con:
        rows = con.execute("SELECT * FROM transactions ORDER BY id DESC").fetchall()
    return render_template("transactions.html", rows=rows)


def trigger_stk_push(phone, amount, account_ref="SmartSavings", desc="Savings Deposit"):
    consumer_key = os.environ.get("MPESA_CONSUMER_KEY", "").strip()
    consumer_secret = os.environ.get("MPESA_CONSUMER_SECRET", "").strip()
    shortcode = os.environ.get("MPESA_SHORTCODE", "").strip()
    passkey = os.environ.get("MPESA_PASSKEY", "").strip()
    callback_url = os.environ.get("MPESA_CALLBACK_URL", "").strip()
    mpesa_env = os.environ.get("MPESA_ENV", "sandbox").strip().lower()

    if not all([consumer_key, consumer_secret, shortcode, passkey, callback_url]):
        return {"ok": False, "error": "M-Pesa credentials/callback URL are not configured yet."}

    base_url = "https://api.safaricom.co.ke" if mpesa_env == "production" else "https://sandbox.safaricom.co.ke"
    try:
        token_resp = requests.get(
            f"{base_url}/oauth/v1/generate?grant_type=client_credentials",
            auth=(consumer_key, consumer_secret),
            timeout=15,
        )
        token_resp.raise_for_status()
        access_token = token_resp.json().get("access_token")
        if not access_token:
            return {"ok": False, "error": "Could not obtain M-Pesa access token."}

        import base64
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        password = base64.b64encode(f"{shortcode}{passkey}{timestamp}".encode("utf-8")).decode("utf-8")
        stk_amount = max(1, int(round(float(amount))))

        payload = {
            "BusinessShortCode": shortcode,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": stk_amount,
            "PartyA": phone,
            "PartyB": shortcode,
            "PhoneNumber": phone,
            "CallBackURL": callback_url,
            "AccountReference": account_ref[:12],
            "TransactionDesc": desc[:13],
        }
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        stk_resp = requests.post(
            f"{base_url}/mpesa/stkpush/v1/processrequest",
            json=payload,
            headers=headers,
            timeout=20,
        )
        data = stk_resp.json()
        if stk_resp.ok and data.get("ResponseCode") == "0":
            return {
                "ok": True,
                "merchant_request_id": data.get("MerchantRequestID"),
                "checkout_request_id": data.get("CheckoutRequestID"),
                "customer_message": data.get("CustomerMessage", "STK Push sent to your phone."),
            }
        return {"ok": False, "error": data.get("errorMessage") or data.get("ResponseDescription") or "STK Push failed."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def normalize_mpesa_phone(raw_phone):
    digits = "".join(ch for ch in (raw_phone or "") if ch.isdigit())
    if digits.startswith("0") and len(digits) == 10:
        return "254" + digits[1:]
    if digits.startswith("254") and len(digits) == 12:
        return digits
    if len(digits) == 9 and digits[0] in ("1", "7"):
        return "254" + digits
    return None


@app.route("/deposit", methods=["GET", "POST"])
@login_required
def deposit():
    if request.method == "POST":
        amount = parse_amount(request.form.get("amount"))
        phone = normalize_mpesa_phone(request.form.get("phone"))
        note = request.form.get("note", "").strip()[:100]
        if amount is None:
            flash("Enter a valid amount greater than zero.", "error")
        elif phone is None:
            flash("Enter a valid Kenyan M-Pesa phone number (e.g. 0712345678).", "error")
        else:
            ensure_pending_payments_table()
            ensure_goal_column()
            now_str = datetime.now().strftime("%d %b %Y, %I:%M %p")
            stk = trigger_stk_push(phone, amount, desc=note or "Savings Deposit")
            if not stk.get("ok"):
                flash(f"STK Push not sent: {stk.get('error')}", "error")
            else:
                with db() as con:
                    con.execute(
                        """
                        INSERT OR IGNORE INTO pending_payments(
                            checkout_request_id, merchant_request_id, phone, amount,
                            note, status, created_at, updated_at
                        ) VALUES(?,?,?,?,?,?,?,?)
                        """,
                        (
                            stk.get("checkout_request_id"),
                            stk.get("merchant_request_id"),
                            phone,
                            amount,
                            note,
                            "pending",
                            now_str,
                            now_str,
                        ),
                    )
                    gid = request.form.get("goal_id") or None
                    con.execute("UPDATE pending_payments SET goal_id = ? WHERE checkout_request_id = ?", (gid, stk.get("checkout_request_id")))
                    con.commit()
                flash("STK Push sent. Complete the prompt on your phone to confirm your deposit.", "success")
                return redirect(url_for("dashboard"))
    return render_template("transaction_form.html", action="Deposit", kind="deposit", goals=goal_list())
@app.route("/withdraw", methods=["GET", "POST"])
@login_required
def withdraw():
    if request.method == "POST":
        amount = parse_amount(request.form.get("amount"))
        note = request.form.get("note", "").strip()[:100]
        if amount is None:
            flash("Enter a valid amount greater than zero.", "error")
        elif amount > balance():
            flash("Insufficient savings balance.", "error")
        else:
            with db() as con:
                con.execute("INSERT INTO transactions(kind, amount, note, created_at) VALUES(?,?,?,?)",
                            ("withdrawal", amount, note, datetime.now().strftime("%d %b %Y, %I:%M %p")))
            flash("Withdrawal recorded.", "success")
            return redirect(url_for("dashboard"))
    return render_template("transaction_form.html", action="Withdraw", kind="withdrawal")

@app.route("/goals", methods=["GET", "POST"])
@login_required
def goals():
    if request.method == "POST":
        title = request.form.get("title", "").strip()[:60]
        target = parse_amount(request.form.get("target"))
        if not title or target is None:
            flash("Enter a goal name and a valid target amount.", "error")
        else:
            with db() as con:
                con.execute("INSERT INTO goals(title,target,saved,created_at) VALUES(?,?,0,?)",
                            (title, target, datetime.now().strftime("%d %b %Y")))
            flash("Savings goal created.", "success")
            return redirect(url_for("goals"))
    with db() as con:
        rows = con.execute("SELECT * FROM goals ORDER BY id DESC").fetchall()
    return render_template("goals.html", goals=rows)

def parse_amount(value):
    try:
        amount = round(float(value), 2)
        if amount <= 0 or amount > 100000000:
            return None
        return amount
    except (TypeError, ValueError):
        return None

@app.route("/about")
@login_required
def about():
    return render_template("about.html")


@app.route("/payments/callback", methods=["POST"])
def mpesa_callback():
    ensure_pending_payments_table()
    ensure_goal_column()
    payload = request.get_json(silent=True) or {}
    stk_cb = (payload.get("Body") or {}).get("stkCallback") or {}

    checkout_req_id = stk_cb.get("CheckoutRequestID")
    result_code = stk_cb.get("ResultCode")
    result_desc = stk_cb.get("ResultDesc", "")

    if not checkout_req_id:
        return {"ResultCode": 0, "ResultDesc": "Accepted"}, 200

    receipt_no = None
    cb_items = ((stk_cb.get("CallbackMetadata") or {}).get("Item")) or []
    for item in cb_items:
        if item.get("Name") == "MpesaReceiptNumber":
            receipt_no = str(item.get("Value"))
            break

    now_str = datetime.now().strftime("%d %b %Y, %I:%M %p")

    with db() as con:
        row = con.execute(
            "SELECT id, phone, amount, note, status, goal_id FROM pending_payments WHERE checkout_request_id = ?",
            (checkout_req_id,),
        ).fetchone()

        if row is None:
            return {"ResultCode": 0, "ResultDesc": "Accepted"}, 200

        if str(result_code) == "0":
            if row["status"] != "completed":
                con.execute(
                    """
                    UPDATE pending_payments
                    SET status = 'completed', mpesa_receipt = ?, result_desc = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (receipt_no, result_desc, now_str, row["id"]),
                )
                tx_note = row["note"] or ""
                if receipt_no:
                    tx_note = f"{tx_note} (Ref: {receipt_no})".strip()
                con.execute(
                    "INSERT INTO transactions(kind, amount, note, created_at) VALUES(?,?,?,?)",
                    ("deposit", row["amount"], tx_note[:100], now_str),
                )
                if row["goal_id"]:
                    con.execute("UPDATE goals SET saved = saved + ? WHERE id = ?", (row["amount"], row["goal_id"]))
        else:
            if row["status"] == "pending":
                new_status = "cancelled" if str(result_code) == "1032" else "failed"
                con.execute(
                    """
                    UPDATE pending_payments
                    SET status = ?, result_desc = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (new_status, result_desc, now_str, row["id"]),
                )
        con.commit()

    return {"ResultCode": 0, "ResultDesc": "Accepted"}, 200


def ensure_goal_column():
    ensure_pending_payments_table()
    with db() as con:
        try:
            con.execute("ALTER TABLE pending_payments ADD COLUMN goal_id INTEGER")
            con.commit()
        except Exception:
            pass


def goal_list():
    with db() as con:
        return con.execute("SELECT id, title FROM goals ORDER BY id DESC").fetchall()


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)

