read -s -p "Consumer Key: " DARAJA_KEY; echo
read -s -p "Consumer Secret: " DARAJA_SECRET; echo
read -s -p "Passkey: " DARAJA_PASSKEY; echo
export DARAJA_KEY DARAJA_SECRET DARAJA_PASSKEY
export DARAJA_SHORTCODE="174379"
python -c "import mpesa; print(mpesa.stk_push('254725082891', 1))"
