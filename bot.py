import logging
import time
from datetime import datetime

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

from config import (
    TELEGRAM_TOKEN, CURRENCY, ADMIN_CONTACT, ADMIN_PHONE, WAVE_NUMBER, WAVE_NAME,
    ADMIN_ID, VIP_PLANS, RESPONSIBLE_GAMBLING_NOTICE,
)
import database as db
import football_api as api
import payments
import scheduler

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# Anti-spam simple : dernière requête /pronostics par utilisateur (en mémoire)
_last_prono_request = {}
PRONO_COOLDOWN_SECONDS = 5


def format_prono(p, is_vip):
    try:
        p_date = datetime.strptime(p['match_date'], '%Y-%m-%d').strftime('%d/%m')
    except Exception:
        p_date = "Auj."
    status = "✅ GRATUIT" if p['is_free'] else "💎 VIP"
    analysis_text = p['analysis'] if 'analysis' in p.keys() else None
    confidence_text = p['confidence'] if 'confidence' in p.keys() else None
    analysis = f"\n📝 **Analyse :** {analysis_text}" if (is_vip or p['is_free']) and analysis_text else ""
    confidence = f"\n🔥 **Confiance (marché) :** {confidence_text}" if (is_vip or p['is_free']) and confidence_text else ""
    return (
        f"📅 Date : {p_date}\n"
        f"🏟 **{p['match_name']}**\n"
        f"🎯 Prono : {p['prediction']}\n"
        f"📈 Côte : {p['odds']}"
        f"{confidence}{analysis}\n"
        f"🏷 Statut : {status}\n"
        f"----------------------------\n"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    is_new = db.get_user(user.id) is None
    db.add_user(user.id, user.username)

    welcome_text = (
        f"⚽️ **Bienvenue sur Pronos VIP !** ⚽️\n\n"
        f"Salut {user.first_name}, je suis ton assistant pronostics sportifs.\n\n"
    )

    if is_new:
        users = db.get_all_users()
        if len(users) <= 50:
            db.activate_vip(user.id, 2)
            welcome_text += "🎁 **CADEAU DE LANCEMENT** : tu fais partie des 50 premiers inscrits, profite de **2 JOURS VIP OFFERTS** ! 🔥\n\n"

    welcome_text += (
        f"🏆 Chaque jour, je récupère les cotes des principaux bookmakers et je calcule "
        f"un niveau de confiance basé sur le consensus réel du marché.\n\n"
        f"Utilise le menu ci-dessous pour commencer."
        f"{RESPONSIBLE_GAMBLING_NOTICE}"
    )

    keyboard = [
        [KeyboardButton("📊 Pronostics du jour")],
        [KeyboardButton("💎 Devenir VIP"), KeyboardButton("🎁 Parrainer & Gagner")],
        [KeyboardButton("📲 Contacter le Propriétaire"), KeyboardButton("❓ Aide")],
    ]
    await update.message.reply_text(welcome_text, reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True), parse_mode='Markdown')


async def generate_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if str(update.effective_user.id) != ADMIN_ID:
        return
    if not context.args or len(context.args) < 2:
        await update.message.reply_text("Usage: `/gen CODE JOURS` (Ex: `/gen VIP30 30`)", parse_mode='Markdown')
        return
    code, days = context.args[0], int(context.args[1])
    if db.generate_vip_code(code, days):
        await update.message.reply_text(f"✅ **Code VIP généré :** `{code}` ({days} jours)", parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ Ce code existe déjà.")


async def activate_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/activer VOTRE_CODE`", parse_mode='Markdown')
        return
    success, days = db.use_vip_code(update.effective_user.id, context.args[0])
    if success:
        await update.message.reply_text(f"🎉 **Félicitations !** Ton accès VIP a été activé pour {days} jours.", parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ Code invalide ou déjà utilisé.")


async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if str(update.effective_user.id) != ADMIN_ID:
        return
    if not context.args:
        return
    msg = " ".join(context.args)
    user_ids = db.get_all_users()
    count = 0
    for uid in user_ids:
        try:
            await context.bot.send_message(chat_id=uid, text=f"📢 **ANNONCE**\n\n{msg}", parse_mode='Markdown')
            count += 1
        except Exception:
            pass
    await update.message.reply_text(f"✅ Message envoyé à {count} utilisateurs.")


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if str(update.effective_user.id) != ADMIN_ID:
        return
    users = db.get_all_users()
    vip_count = sum(1 for uid in users if db.is_vip(uid))

    stats_msg = (
        "📊 **STATISTIQUES DU BOT** 📊\n\n"
        f"👥 Total utilisateurs : {len(users)}\n"
        f"💎 Membres VIP actifs : {vip_count}\n"
        f"🆓 Membres Gratuits : {len(users) - vip_count}"
    )
    await update.message.reply_text(stats_msg, parse_mode='Markdown')


async def backup_now(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if str(update.effective_user.id) != ADMIN_ID:
        return
    path = db.backup_database()
    await update.message.reply_text(f"✅ Sauvegarde créée : `{path}`", parse_mode='Markdown')


async def pronostics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    # Anti-spam : cooldown court pour éviter les appels API en rafale
    now = time.time()
    if now - _last_prono_request.get(user_id, 0) < PRONO_COOLDOWN_SECONDS:
        await update.message.reply_text("⏳ Doucement ! Réessaie dans quelques secondes.")
        return
    _last_prono_request[user_id] = now

    user_data = db.get_user(user_id)
    is_vip = db.is_vip(user_id) if user_data else False
    pronos = db.get_today_pronostics()

    if not pronos:
        wait_msg = await update.message.reply_text("⏳ Analyse des matchs en cours...")
        try:
            new_pronos = api.generate_predictions()
            if new_pronos:
                for p in new_pronos:
                    db.add_pronostic(
                        p['match_name'], p['league'], p['prediction'], p['odds'],
                        p['match_date'], p['is_free'], p.get('analysis'), p.get('confidence')
                    )
                pronos = db.get_today_pronostics()
            await wait_msg.delete()
        except Exception as e:
            logger.error(f"Erreur génération pronostics : {e}")
            await wait_msg.edit_text("⚠️ Réessaie dans un instant.")
            return

    if not pronos:
        await update.message.reply_text("Désolé, aucun match disponible pour le moment.")
        return

    message = "📅 **PRONOSTICS DU JOUR** 📅\n\n"
    for p in pronos:
        if not is_vip and not p['is_free']:
            continue
        message += format_prono(p, is_vip)

    me = await context.bot.get_me()
    share_link = f"https://t.me/share/url?url=https://t.me/{me.username}?start={user_id}&text=Regarde ce bot de pronostics ! ⚽️"
    keyboard = [[InlineKeyboardButton("📲 Partager ce prono à un ami", url=share_link)]]

    if not is_vip:
        message += "\n🚀 *Passe en VIP pour tout voir !*"
    message += RESPONSIBLE_GAMBLING_NOTICE

    await update.message.reply_text(message, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))


async def vip_offer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Affiche les offres VIP avec paiement automatique (CinetPay) + option manuelle (Wave)."""
    user_id = update.effective_user.id
    text = "💎 **DEVENIR VIP**\n\nChoisis ta formule (paiement automatique, activation immédiate) :\n"
    buttons = []
    for days, price in VIP_PLANS.items():
        link = payments.create_payment_link(user_id, days, price)
        if link:
            buttons.append([InlineKeyboardButton(f"{days} jours - {price} {CURRENCY}", url=link)])

    if buttons:
        await update.message.reply_text(text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(buttons))
    else:
        # Paiement automatisé non configuré -> fallback manuel
        await update.message.reply_text(
            f"💎 **VIP**\n\nPour l'instant, paiement manuel uniquement :\n"
            f"Wave : `{WAVE_NUMBER}` ({WAVE_NAME})\n"
            f"Puis contacte {ADMIN_CONTACT} pour recevoir ton code d'activation.",
            parse_mode='Markdown',
        )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text == "📊 Pronostics du jour":
        await pronostics(update, context)
    elif text == "💎 Devenir VIP":
        await vip_offer(update, context)
    elif text == "🎁 Parrainer & Gagner":
        me = await context.bot.get_me()
        link = f"https://t.me/{me.username}?start={update.effective_user.id}"
        await update.message.reply_text(f"🎁 **PARRAINAGE**\n\nLien: `{link}`", parse_mode='Markdown')
    elif text == "📲 Contacter le Propriétaire":
        await update.message.reply_text(f"Contact: {ADMIN_CONTACT}\nTel: {ADMIN_PHONE}")
    elif text == "❓ Aide":
        await update.message.reply_text(f"Aide: {ADMIN_CONTACT}")


def main():
    db.init_db()
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("gen", generate_code))
    app.add_handler(CommandHandler("activer", activate_code))
    app.add_handler(CommandHandler("diffuser", broadcast))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("backup", backup_now))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Tâches planifiées : rappel expiration VIP (10h) et sauvegarde DB (04h)
    app.job_queue.run_daily(scheduler.check_vip_expirations, time=datetime.strptime("10:00", "%H:%M").time())
    app.job_queue.run_daily(scheduler.daily_backup, time=datetime.strptime("04:00", "%H:%M").time())

    logger.info("Bot démarré.")
    app.run_polling(drop_pending_updates=True)


if __name__ == '__main__':
    main()
