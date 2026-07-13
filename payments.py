"""
Intégration CinetPay pour automatiser l'activation VIP après paiement mobile money
(Wave, Orange Money, MTN...) sans intervention manuelle de l'admin.

Pré-requis : créer un compte marchand sur https://cinetpay.com et récupérer
CINETPAY_API_KEY + CINETPAY_SITE_ID à mettre dans le .env.

Fonctionnement :
1. create_payment_link() génère un lien de paiement -> envoyé à l'utilisateur dans bot.py
2. L'utilisateur paie sur la page CinetPay (choix Wave/OM/MTN/carte)
3. CinetPay appelle NOTIFY_URL (voir webhook_server.py) pour confirmer le paiement
4. verify_and_activate() vérifie le statut réel auprès de CinetPay puis active le VIP
"""

import uuid
import requests
from config import CINETPAY_API_KEY, CINETPAY_SITE_ID, NOTIFY_URL
import database as db

CINETPAY_INIT_URL = "https://api-checkout.cinetpay.com/v2/payment"
CINETPAY_CHECK_URL = "https://api-checkout.cinetpay.com/v2/payment/check"


def create_payment_link(user_id: int, plan_days: int, amount: int):
    """Crée une transaction CinetPay et retourne l'URL de paiement à envoyer au client."""
    if not CINETPAY_API_KEY or not CINETPAY_SITE_ID:
        return None  # paiement automatisé non configuré, fallback sur Wave manuel

    transaction_id = f"{user_id}-{uuid.uuid4().hex[:8]}"
    payload = {
        "apikey": CINETPAY_API_KEY,
        "site_id": CINETPAY_SITE_ID,
        "transaction_id": transaction_id,
        "amount": amount,
        "currency": "XOF",
        "description": f"Abonnement VIP Pronos - {plan_days} jours",
        "notify_url": NOTIFY_URL,
        "return_url": NOTIFY_URL,
        "channels": "ALL",
        "metadata": str(user_id),
        "lang": "FR",
    }
    try:
        response = requests.post(CINETPAY_INIT_URL, json=payload, timeout=15)
        data = response.json()
        if data.get("code") == "201":
            db.record_payment(transaction_id, user_id, amount, plan_days)
            return data["data"]["payment_url"]
        return None
    except Exception as e:
        print(f"[payments] Erreur création paiement CinetPay : {e}")
        return None


def verify_and_activate(transaction_id: str):
    """
    Vérifie le vrai statut du paiement auprès de CinetPay (ne JAMAIS faire confiance
    au seul appel webhook sans cette vérification, pour éviter les fausses activations).
    Retourne (user_id, plan_days) si activé, sinon (None, None).
    """
    payload = {
        "transaction_id": transaction_id,
        "site_id": CINETPAY_SITE_ID,
        "apikey": CINETPAY_API_KEY,
    }
    try:
        response = requests.post(CINETPAY_CHECK_URL, json=payload, timeout=15)
        data = response.json()
        if data.get("data", {}).get("status") == "ACCEPTED":
            payment = db.get_payment(transaction_id)
            if payment and payment['status'] != 'ACCEPTED':
                db.set_vip(payment['user_id'], payment['plan_days'])
                db.update_payment_status(transaction_id, "ACCEPTED")
                return payment['user_id'], payment['plan_days']
    except Exception as e:
        print(f"[payments] Erreur vérification CinetPay : {e}")
    return None, None
