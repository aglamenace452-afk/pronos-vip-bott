import sqlite3
import shutil
import os
from datetime import datetime, timedelta
from config import DATABASE_PATH


def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    schema_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.sql')
    with open(schema_path, 'r') as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


# --- Utilisateurs ---

def add_user(user_id, username):
    conn = get_db_connection()
    conn.execute('INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)', (user_id, username))
    conn.commit()
    conn.close()


def get_user(user_id):
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE user_id = ?', (user_id,)).fetchone()
    conn.close()
    return user


def set_vip(user_id, days):
    expiry = (datetime.now() + timedelta(days=days)).strftime('%Y-%m-%d %H:%M:%S')
    conn = get_db_connection()
    conn.execute('UPDATE users SET is_vip = 1, vip_expiry = ? WHERE user_id = ?', (expiry, user_id))
    conn.commit()
    conn.close()


# Alias conservé pour compatibilité avec le code existant (bot.py appelle activate_vip)
def activate_vip(user_id, days):
    set_vip(user_id, days)


def is_vip(user_id):
    """Fonction qui manquait dans la version originale et faisait planter /stats."""
    user = get_user(user_id)
    if not user or not user['is_vip']:
        return False
    if user['vip_expiry']:
        try:
            expiry = datetime.strptime(user['vip_expiry'], '%Y-%m-%d %H:%M:%S')
            return expiry > datetime.now()
        except ValueError:
            return False
    return False


def get_expiring_vip_users(days_before=2):
    """Utilisateurs VIP dont l'abonnement expire dans `days_before` jours (pour rappel)."""
    target_date = (datetime.now() + timedelta(days=days_before)).strftime('%Y-%m-%d')
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT user_id, vip_expiry FROM users WHERE is_vip = 1 AND date(vip_expiry) = date(?)",
        (target_date,)
    ).fetchall()
    conn.close()
    return rows


def get_all_users():
    conn = get_db_connection()
    users = conn.execute('SELECT user_id FROM users').fetchall()
    conn.close()
    return [u['user_id'] for u in users]


# --- Pronostics ---

def add_pronostic(match_name, league, prediction, odds, match_date, is_free=False, analysis=None, confidence=None):
    conn = get_db_connection()
    conn.execute('''
        INSERT INTO pronostics (match_name, league, prediction, odds, match_date, is_free, analysis, confidence)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (match_name, league, prediction, odds, match_date, is_free, analysis, confidence))
    conn.commit()
    conn.close()


def get_today_pronostics():
    today = datetime.now().strftime('%Y-%m-%d')
    conn = get_db_connection()
    pronos = conn.execute('SELECT * FROM pronostics WHERE match_date >= ? ORDER BY match_date ASC', (today,)).fetchall()
    conn.close()
    return pronos


# --- Codes VIP manuels ---

def generate_vip_code(code, days):
    conn = get_db_connection()
    try:
        conn.execute('INSERT INTO vip_codes (code, duration_days) VALUES (?, ?)', (code, days))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def use_vip_code(user_id, code):
    conn = get_db_connection()
    vip_code = conn.execute('SELECT * FROM vip_codes WHERE code = ? AND is_used = 0', (code,)).fetchone()
    if vip_code:
        days = vip_code['duration_days']
        conn.execute('UPDATE vip_codes SET is_used = 1, used_by = ? WHERE code = ?', (user_id, code))
        conn.commit()
        conn.close()
        set_vip(user_id, days)
        return True, days
    conn.close()
    return False, 0


# --- Paiement automatisé (CinetPay) ---

def record_payment(transaction_id, user_id, amount, plan_days):
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO payments (transaction_id, user_id, amount, plan_days, status) VALUES (?, ?, ?, ?, 'PENDING')",
        (transaction_id, user_id, amount, plan_days)
    )
    conn.commit()
    conn.close()


def get_payment(transaction_id):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM payments WHERE transaction_id = ?", (transaction_id,)).fetchone()
    conn.close()
    return row


def update_payment_status(transaction_id, status):
    conn = get_db_connection()
    conn.execute("UPDATE payments SET status = ? WHERE transaction_id = ?", (status, transaction_id))
    conn.commit()
    conn.close()


# --- Sauvegarde ---

def backup_database():
    os.makedirs("backups", exist_ok=True)
    backup_name = f"backups/backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    shutil.copy(DATABASE_PATH, backup_name)
    return backup_name
