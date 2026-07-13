# Pronos VIP — Bot Telegram

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copier `.env.example` en `.env` (ou compléter le `.env` déjà fourni) et remplir :
- `OPENAI_API_KEY` (nécessaire pour la génération d'analyse)
- `CINETPAY_API_KEY` / `CINETPAY_SITE_ID` (optionnel, pour le paiement automatisé — sans ça le bot propose Wave manuel)

## Lancer le bot

```bash
python bot.py
```

## Lancer le serveur de paiement (optionnel, si CinetPay configuré)

Ce serveur doit être accessible publiquement (nom de domaine + HTTPS ou reverse proxy) à
l'adresse renseignée dans `NOTIFY_URL`.

```bash
python webhook_server.py
# ou en production :
gunicorn -w 2 -b 0.0.0.0:5000 webhook_server:app
```

## Déploiement permanent (Linux, avec redémarrage automatique)

```bash
sudo cp pronos_bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable pronos_bot
sudo systemctl start pronos_bot
sudo systemctl status pronos_bot
```

Voir les logs : `tail -f bot.log` ou `journalctl -u pronos_bot -f`

## Commandes admin (Telegram, depuis le compte ADMIN_ID)

- `/gen CODE JOURS` — générer un code VIP manuel (ex: `/gen PROMO30 30`)
- `/activer CODE` — un utilisateur active un code reçu
- `/diffuser MESSAGE` — envoyer un message à tous les utilisateurs
- `/stats` — statistiques (utilisateurs, VIP actifs)
- `/backup` — forcer une sauvegarde immédiate de la base

Les rappels d'expiration VIP et la sauvegarde automatique tournent chaque jour sans
intervention (10h et 4h du matin respectivement).

## Restaurer une sauvegarde

```bash
cp backups/backup_AAAAMMJJ_HHMMSS.db bot_database.db
```

## Sécurité — à faire avant la mise en production

1. Régénérer le token Telegram via @BotFather (le token actuel a circulé dans un chat)
2. Régénérer les clés The Odds API et football-data.org
3. Ne jamais committer `.env` dans un dépôt Git (déjà exclu via `.gitignore`)
