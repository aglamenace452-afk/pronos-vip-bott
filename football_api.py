import requests
from datetime import datetime
from config import THE_ODDS_API_KEYS
from openai import OpenAI
import json
import statistics

client = OpenAI()  # Utilise les variables d'environnement préconfigurées


def compute_market_consensus(event, chosen_name):
    """
    Calcule, à partir de TOUS les bookmakers renvoyés par l'API (donnée réelle),
    la cote moyenne, l'écart entre bookmakers, et la probabilité implicite
    (avec retrait de la marge du bookmaker) pour l'issue choisie.
    """
    odds_for_outcome = []
    nb_bookmakers = 0

    for bookmaker in event.get('bookmakers', []):
        nb_bookmakers += 1
        try:
            outcomes = bookmaker['markets'][0]['outcomes']
        except (KeyError, IndexError):
            continue

        # Retire la marge du bookmaker (overround) sur CE bookmaker précis
        implied_probs = {o['name']: 1 / o['price'] for o in outcomes if o['price'] > 0}
        total_implied = sum(implied_probs.values())
        if total_implied == 0:
            continue

        for o in outcomes:
            if o['name'] == chosen_name and o['price'] > 0:
                fair_prob = implied_probs[o['name']] / total_implied  # normalisé à 100%
                odds_for_outcome.append(fair_prob)

    if not odds_for_outcome:
        return None

    avg_fair_prob = statistics.mean(odds_for_outcome)
    spread = (max(odds_for_outcome) - min(odds_for_outcome)) if len(odds_for_outcome) > 1 else 0

    return {
        'nb_bookmakers': nb_bookmakers,
        'fair_probability': round(avg_fair_prob * 100, 1),  # % réel, marge retirée
        'agreement_spread': round(spread * 100, 1),  # écart entre bookmakers, en points de %
    }


def get_ai_analysis(match_name, prediction, odds, market_data):
    """Demande à l'IA une analyse basée sur les VRAIES données de marché calculées ci-dessus."""

    if market_data:
        market_context = (
            f"Données de marché réelles : {market_data['nb_bookmakers']} bookmakers consultés. "
            f"Probabilité implicite moyenne (marge retirée) pour ce pronostic : {market_data['fair_probability']}%. "
            f"Écart d'opinion entre bookmakers : {market_data['agreement_spread']} points "
            f"({'marché très aligné' if market_data['agreement_spread'] < 3 else 'marché partagé'})."
        )
    else:
        market_context = "Aucune donnée de marché supplémentaire disponible."

    prompt = f"""
Tu es un analyste sportif rigoureux. Voici un match : {match_name}.
Pronostic envisagé : {prediction}, à la cote de {odds}.

{market_context}

Rédige une analyse de 2 phrases maximum en français qui s'appuie STRICTEMENT sur les
données de marché ci-dessus (nombre de bookmakers, probabilité implicite, niveau d'accord).
Ne prétends jamais connaître la forme, les compos ou les blessures : tu n'as pas ces données.
Si le marché est peu aligné (écart élevé), dis-le clairement, ça réduit la fiabilité du pari.

Réponds au format JSON strict : {{"analyse": "votre analyse"}}
"""
    try:
        response = client.chat.completions.create(
            model="gpt-5-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )
        return json.loads(response.choices[0].message.content)
    except Exception:
        return {"analyse": "Analyse indisponible pour ce match."}


def get_all_matches_with_odds():
    """Récupère les matchs, calcule une vraie confiance de marché, puis génère l'analyse IA."""
    all_predictions = []

    if not THE_ODDS_API_KEYS:
        return []

    data = []
    for key in THE_ODDS_API_KEYS:
        url = f"https://api.the-odds-api.com/v4/sports/soccer/odds/?apiKey={key}&regions=eu&markets=h2h"
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data:
                    break
        except Exception:
            continue

    if not data:
        return []

    for i, event in enumerate(data[:10]):
        home = event.get('home_team', 'Equipe A')
        away = event.get('away_team', 'Equipe B')
        league = event.get('sport_title', 'Football')
        match_name = f"{home} vs {away}"

        odds_value = 1.80
        prediction = f"Victoire de {home}"
        chosen_name = home

        if event.get('bookmakers'):
            outcomes = event['bookmakers'][0]['markets'][0]['outcomes']
            best_outcome = min(outcomes, key=lambda x: x['price'])
            odds_value = best_outcome['price']
            chosen_name = best_outcome['name']
            prediction = f"Victoire de {chosen_name}" if chosen_name != "Draw" else "Match Nul"

        match_date = (
            event.get('commence_time', '').split('T')[0]
            if 'commence_time' in event
            else datetime.now().strftime('%Y-%m-%d')
        )

        # Confiance = vraie probabilité de marché (marge retirée), PAS inventée par l'IA
        market_data = compute_market_consensus(event, chosen_name)
        confidence = f"{market_data['fair_probability']}%" if market_data else "N/A"

        ai_data = get_ai_analysis(match_name, prediction, odds_value, market_data)

        all_predictions.append({
            'match_name': match_name,
            'league': league,
            'prediction': prediction,
            'odds': odds_value,
            'match_date': match_date,
            'is_free': True if i == 0 else False,
            'analysis': ai_data.get('analyse'),
            'confidence': confidence,
        })

    return all_predictions


def generate_predictions():
    return get_all_matches_with_odds()
