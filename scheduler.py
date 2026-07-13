"""
Tâches planifiées, enregistrées dans bot.py via le JobQueue de python-telegram-bot.
"""

import logging
from telegram.ext import ContextTypes
import database as db

logger = logging.getLogger(__name__)


async def check_vip_expirations(context: ContextTypes.DEFAULT_TYPE):
    """Prévient les utilisateurs dont le VIP expire dans 2 jours."""
    expiring = db.get_expiring_vip_users(days_before=2)
    for row in expiring:
        try:
            await context.bot.send_message(
                chat_id=row['user_id'],
                text=(
                    "⏳ **Ton abonnement VIP expire dans 2 jours !**\n\n"
                    "Renouvelle-le dès maintenant via 💎 Devenir VIP pour ne pas perdre l'accès "
                    "aux pronostics premium."
                ),
                parse_mode='Markdown',
            )
        except Exception as e:
            logger.warning(f"Impossible de notifier {row['user_id']}: {e}")


async def daily_backup(context: ContextTypes.DEFAULT_TYPE):
    """Sauvegarde quotidienne de la base SQLite dans backups/."""
    try:
        backup_path = db.backup_database()
        logger.info(f"Sauvegarde effectuée : {backup_path}")
    except Exception as e:
        logger.error(f"Échec de la sauvegarde : {e}")
