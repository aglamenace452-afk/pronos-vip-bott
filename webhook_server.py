"""
Serveur web séparé (à lancer en plus du bot) qui reçoit les notifications
de paiement de CinetPay et active le VIP automatiquement.

Doit être exposé publiquement (nom de domaine + HTTPS, ou reverse proxy nginx)
à l'adresse configurée dans NOTIFY_URL du .env.

Lancement : python webhook_server.py
En production : gunicorn -w 2 -b 0.0.0.0:5000 webhook_server:app
"""

import asyncio
from flask import Flask, request
from telegram import Bot
import payments
from config import TELEGRAM_TOKEN, RESPONSIBLE_GAMBLING_NOTICE

app = Flask(__name__)
bot = Bot(token=TELEGRAM_TOKEN)


@app.route("/notify", methods=["POST"])
def notify():
    # CinetPay envoie cpm_trans_id en POST classique (form-data)
    trans_id = request.form.get("cpm_trans_id")
    if not trans_id and request.is_json:
        trans_id = request.json.get("transaction_id")

    if not trans_id:
        return "missing transaction_id", 400

    user_id, days = payments.verify_and_activate(trans_id)

    if user_id:
        try:
            asyncio.run(bot.send_message(
                chat_id=user_id,
                text=(
                    f"✅ **Paiement confirmé !**\n\nTon accès VIP est activé pour {days} jours. "
                    f"Tape sur 📊 Pronostics du jour pour en profiter !"
                    f"{RESPONSIBLE_GAMBLING_NOTICE}"
                ),
                parse_mode='Markdown',
            ))
        except Exception as e:
            print(f"[webhook] Impossible de notifier l'utilisateur {user_id}: {e}")

    return "OK", 200


@app.route("/notify", methods=["GET"])
def notify_check():
    # CinetPay vérifie parfois que l'URL répond bien en GET
    return "OK", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
