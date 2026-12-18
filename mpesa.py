import os, base64, requests
from datetime import datetime

BASE = "https://sandbox.safaricom.co.ke"

def token():
    r = requests.get(BASE + "/oauth/v1/generate?grant_type=client_credentials",
        auth=(os.environ["DARAJA_KEY"], os.environ["DARAJA_SECRET"]), timeout=20)
    r.raise_for_status()
    return r.json()["access_token"]

def _pw():
    ts = datetime.now().strftime("%Y%m%d%H%M%S")
    raw = os.environ["DARAJA_SHORTCODE"] + os.environ["DARAJA_PASSKEY"] + ts
    return base64.b64encode(raw.encode()).decode(), ts

def stk_push(phone, amount):
    pw, ts = _pw()
    body = {"BusinessShortCode": os.environ["DARAJA_SHORTCODE"],
        "Password": pw, "Timestamp": ts,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": int(amount), "PartyA": phone,
        "PartyB": os.environ["DARAJA_SHORTCODE"], "PhoneNumber": phone,
        "CallBackURL": "https://example.com/callback",
        "AccountReference": "Savings", "TransactionDesc": "Savings deposit"}
    r = requests.post(BASE + "/mpesa/stkpush/v1/processrequest", json=body,
        headers={"Authorization": "Bearer " + token()}, timeout=30)
    return r.json()

def stk_query(checkout_id):
    pw, ts = _pw()
    body = {"BusinessShortCode": os.environ["DARAJA_SHORTCODE"],
        "Password": pw, "Timestamp": ts, "CheckoutRequestID": checkout_id}
    r = requests.post(BASE + "/mpesa/stkpushquery/v1/query", json=body,
        headers={"Authorization": "Bearer " + token()}, timeout=30)
    return r.json()
