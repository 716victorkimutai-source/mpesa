#!/data/data/com.termux/files/usr/bin/bash
URL=$(grep -o "https://[a-z0-9-]*\.trycloudflare\.com" ~/tunnel.log | tail -1)
[ -z "$URL" ] && { echo "No tunnel address found"; exit 1; }
export MPESA_CALLBACK_URL="$URL/mpesa/callback"
echo "Callback: $MPESA_CALLBACK_URL"
read -s -p "Consumer Key: " MPESA_CONSUMER_KEY; echo
read -s -p "Consumer Secret: " MPESA_CONSUMER_SECRET; echo
read -s -p "Passkey: " MPESA_PASSKEY; echo
read -p "Shortcode (174379 = sandbox): " MPESA_SHORTCODE
read -p "Mode (sandbox/production): " MPESA_ENV
export MPESA_CONSUMER_KEY MPESA_CONSUMER_SECRET MPESA_PASSKEY MPESA_SHORTCODE MPESA_ENV
export FLASK_SECRET="${FLASK_SECRET:-$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')}"
python app.py
