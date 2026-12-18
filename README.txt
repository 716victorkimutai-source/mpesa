M-PESA SMART SAVINGS — ANDROID / TERMUX EDITION
================================================

WHAT THIS VERSION DOES
- Mobile-friendly graphical interface opened in your phone browser
- PIN setup and login
- Record deposits and withdrawals
- Prevent withdrawals above the recorded balance
- View transaction history
- Create savings goals
- Store records locally in SQLite (savings.db)

IMPORTANT
This is currently a local learning/demo savings tracker. Recording a deposit or
withdrawal here does NOT move real money through M-Pesa. Daraja Sandbox is a
separate integration stage and must be configured with your own test credentials.
Never paste your Daraja consumer secret, passkey, or PIN into a public chat.

INSTALL IN TERMUX
1. Extract this ZIP into a folder named mpesa_smart_savings.
2. Open Termux and run:

   pkg update -y
   pkg install python unzip -y
   python -m pip install --upgrade pip
   cd ~/mpesa_smart_savings
   pip install -r requirements.txt
   python app.py

3. Open Chrome on the same phone and visit:

   http://127.0.0.1:5000

4. Create your private app PIN on first launch.

STOP THE SERVER
Return to Termux and press CTRL+C.

START IT AGAIN
   cd ~/mpesa_smart_savings
   python app.py

DATA BACKUP
Your records are stored in savings.db in this project folder. Keep a private
backup of that file. Do not share it because it contains your savings records.

CURRENT LIMITATIONS
- The app does not connect to live M-Pesa or move money.
- Savings goals are created and displayed; automatic allocation to goals is not
  included in this first complete local version.
- This local development server is intended for use on your own phone only.
- Do not expose this server to the public internet.
