import os
from dotenv import load_dotenv

load_dotenv()

# --- Telegram ---
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID")
ADMIN_CONTACT = os.getenv("ADMIN_CONTACT")
ADMIN_PHONE = os.getenv("ADMIN_PHONE")

# --- Paiement Wave (manuel, en complément du paiement automatisé) ---
WAVE_NUMBER = os.getenv("WAVE_NUMBER")
WAVE_NAME = os.getenv("WAVE_NAME")
CURRENCY = os.getenv("CURRENCY", "FCFA")

# --- Base de données ---
DATABASE_PATH = os.getenv("DATABASE_PATH", "bot_database.db")

# --- APIs sportives ---
FOOTBALL_DATA_API_KEY = os.getenv("FOOTBALL_DATA_API_KEY")
_odds_keys = os.getenv("THE_ODDS_API_KEYS", "")
THE_ODDS_API_KEYS = [k.strip() for k in _odds_keys.split(",") if k.strip()]

# --- Paiement automatisé CinetPay (optionnel, voir payments.py) ---
CINETPAY_API_KEY = os.getenv("CINETPAY_API_KEY")
CINETPAY_SITE_ID = os.getenv("CINETPAY_SITE_ID")
NOTIFY_URL = os.getenv("NOTIFY_URL")  # URL publique de webhook_server.py

# --- Offres VIP (jours -> prix en FCFA) ---
VIP_PLANS = {
    7: 1000,
    30: 3000,
}

# --- Limites ---
FREE_PRONO_LIMIT = int(os.getenv("FREE_PRONO_LIMIT", "1"))

# --- Message jeu responsable ---
RESPONSIBLE_GAMBLING_NOTICE = (
    "\n\n⚠️ _Ces pronostics sont indicatifs et ne garantissent aucun gain. "
    "Parie de façon responsable, uniquement ce que tu peux te permettre de perdre._"
)
