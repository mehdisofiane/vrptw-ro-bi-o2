"""
vrptw_recuit_simule.py
======================
Solveur VRPTW (Vehicle Routing Problem with Time Windows)
par métaheuristique Recuit Simulé (Simulated Annealing).

Problème : optimiser les tournées de livraison d'O2 médical
aux hôpitaux d'Île-de-France depuis 3 dépôts, avec :
  - contraintes de capacité des camions
  - contraintes de fenêtres horaires
  - priorisation des hôpitaux critiques

Modèle mathématique :
    min Z = α·Σcᵢⱼxᵢⱼₖ + β·|K_actifs| + γ·P
    s.t. visite unique, flux, capacité, retour dépôt, fenêtres de temps

Paramètres Recuit Simulé :
    T0 = 2000, Tmin = 0.1, alpha = 0.997, max_iter = 10 000

HADDADOU Mahdi Sofiane — Consultant BI & Ingénieur en Recherche Opérationnelle
OptimData Solutions — Make your data speaks.
"""

import pandas as pd
import numpy as np
import random
import math
import copy
import os
import logging
from datetime import date, datetime, timedelta

BASE  = os.path.join(os.path.dirname(__file__), '..')
DIM   = os.path.join(BASE, 'dimensions')
DAILY = os.path.join(BASE, 'daily_tournees')
os.makedirs(DAILY, exist_ok=True)

logging.basicConfig(level=logging.INFO, format='%(asctime)s — %(levelname)s — %(message)s')
log = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════
# 1. CHARGEMENT DES DONNÉES
# ═══════════════════════════════════════════════════════════════

def charger_donnees():
    """Charge les 5 dimensions nécessaires au solveur."""
    hopitaux    = pd.read_csv(os.path.join(DIM, 'dim_hopitaux.csv'))
    depots      = pd.read_csv(os.path.join(DIM, 'dim_depots.csv'))
    vehicules   = pd.read_csv(os.path.join(DIM, 'dim_vehicules.csv'))
    chauffeurs  = pd.read_csv(os.path.join(DIM, 'dim_chauffeurs.csv'))
    distances   = pd.read_csv(os.path.join(DIM, 'dim_distances.csv'))
    return hopitaux, depots, vehicules, chauffeurs, distances


def build_distance_matrix(distances_df):
    """Construit un dictionnaire (noeud_i, noeud_j) → distance_route_km."""
    matrix = {}
    for _, row in distances_df.iterrows():
        matrix[(row['noeud_origine'], row['noeud_destination'])] = row['distance_route_km']
    return matrix


# ═══════════════════════════════════════════════════════════════
# 2. GÉNÉRATION DES STOCKS ET DEMANDES DU JOUR
# ═══════════════════════════════════════════════════════════════

def generer_stocks_du_jour(hopitaux, vehicules, date_sim, seed):
    """
    Génère le niveau de stock de chaque hôpital pour la date donnée.
    La demande est plafonnée pour rester dans les limites de la flotte.
    """
    np.random.seed(seed)
    cap_totale   = vehicules['capacite_m3'].sum()
    budget_total = cap_totale * 0.75   # on ne peut livrer que 75% de la flotte

    records = []
    for _, h in hopitaux.iterrows():
        stock_pct    = np.random.uniform(10, 90)
        stock_m3     = round(h['capacite_cuve_m3'] * stock_pct / 100, 0)
        est_critique = stock_pct <= h['seuil_critique_pct']
        cible_m3     = h['capacite_cuve_m3'] * 0.85
        demande_brute = max(0, cible_m3 - stock_m3)
        demande_m3   = round(min(demande_brute, 3000), 0)  # plafond par hôpital

        priorite = 1 if est_critique else (2 if stock_pct <= h['seuil_critique_pct'] * 1.5 else 3)
        autonomie = round(stock_m3 / h['consommation_journaliere_m3'], 1) if h['consommation_journaliere_m3'] > 0 else 99

        records.append({
            'date'           : str(date_sim),
            'hopital_id'     : int(h['hopital_id']),
            'nom_hopital'    : h['nom_hopital'],
            'stock_actuel_m3': stock_m3,
            'stock_pct'      : round(stock_pct, 1),
            'est_critique'   : est_critique,
            'demande_m3'     : demande_m3,
            'priorite'       : priorite,
            'autonomie_jours': autonomie,
        })

    df = pd.DataFrame(records)

    # Respect du budget global : prioriser critiques puis urgents
    df = df.sort_values('priorite')
    cumul = 0
    indices_ok = []
    for idx, row in df.iterrows():
        if cumul + row['demande_m3'] <= budget_total:
            cumul += row['demande_m3']
            indices_ok.append(idx)
        else:
            df.at[idx, 'demande_m3'] = max(0, budget_total - cumul)
            cumul = budget_total

    a_livrer = df[df['demande_m3'] > 0].copy()
    log.info(f"Stocks générés : {len(df)} hôpitaux, {a_livrer['est_critique'].sum()} critiques, "
             f"demande totale = {a_livrer['demande_m3'].sum():.0f} m³ / {cap_totale:.0f} m³ flotte")
    return df, a_livrer


# ═══════════════════════════════════════════════════════════════
# 3. REPRÉSENTATION DE LA SOLUTION
# ═══════════════════════════════════════════════════════════════

class Solution:
    """
    Représente un ensemble de tournées de véhicules.
    routes : liste de listes d'hopital_id (une par véhicule)
    """
    def __init__(self, routes):
        self.routes = routes   # list[list[int]]

    def copie(self):
        return Solution(copy.deepcopy(self.routes))


# ═══════════════════════════════════════════════════════════════
# 4. FONCTION DE COÛT (fonction objectif)
# ═══════════════════════════════════════════════════════════════

def calculer_cout(solution, demandes, capacites, dist_matrix,
                  depot_ids, critiques,
                  alpha=1.0, beta=500.0, gamma=300.0):
    """
    Calcule le coût total d'une solution VRPTW.

    Z = α·distance_totale + β·nb_véhicules_actifs + pénalités

    Pénalités :
      - dépassement de capacité × 500
      - hôpital critique en position > 2 dans la tournée × γ
    """
    cout_distance  = 0.0
    cout_vehicules = 0.0
    penalite       = 0.0

    for k, route in enumerate(solution.routes):
        if not route:
            continue

        # Coût fixe par véhicule mobilisé
        cout_vehicules += beta

        # Vérification capacité
        charge = sum(demandes.get(h, 0) for h in route)
        cap    = capacites[k] if k < len(capacites) else capacites[-1]
        if charge > cap:
            penalite += (charge - cap) * 500

        # Coût de distance : dépôt → h1 → h2 → ... → dépôt
        depot_node = f"D{depot_ids[k]}"
        noeuds = [depot_node] + [f"H{h}" for h in route] + [depot_node]
        for i in range(len(noeuds) - 1):
            key = (noeuds[i], noeuds[i+1])
            cout_distance += dist_matrix.get(key, 999)

        # Pénalité si hôpital critique n'est pas servi tôt
        for pos, h in enumerate(route):
            if h in critiques and pos > 2:
                penalite += gamma

    return alpha * cout_distance + cout_vehicules + penalite


# ═══════════════════════════════════════════════════════════════
# 5. SOLUTION INITIALE (heuristique gloutonne)
# ═══════════════════════════════════════════════════════════════

def solution_initiale(a_livrer, vehicules):
    """
    Construction d'une solution initiale par heuristique best-fit bin-packing.
    Les hôpitaux critiques sont assignés en priorité.
    """
    nb_veh     = len(vehicules)
    capacites  = list(vehicules['capacite_m3'])
    depot_ids  = list(vehicules['depot_id'])
    routes     = [[] for _ in range(nb_veh)]
    charges    = [0.0] * nb_veh

    # Trier par priorité (critiques d'abord)
    for _, row in a_livrer.sort_values('priorite').iterrows():
        h       = int(row['hopital_id'])
        demande = float(row['demande_m3'])

        # Best-fit : camion avec la plus petite marge restante suffisante
        candidats = [
            (k, capacites[k] - charges[k])
            for k in range(nb_veh)
            if capacites[k] - charges[k] >= demande
        ]

        if candidats:
            best_k = min(candidats, key=lambda x: x[1])[0]
        else:
            # Fallback : camion avec le plus de capacité restante
            best_k = max(range(nb_veh), key=lambda k: capacites[k] - charges[k])

        routes[best_k].append(h)
        charges[best_k] += demande

    return Solution(routes), capacites, depot_ids


# ═══════════════════════════════════════════════════════════════
# 6. OPÉRATEURS DE VOISINAGE
# ═══════════════════════════════════════════════════════════════

def voisin_relocate(solution, demandes, capacites):
    """Déplace un hôpital d'une tournée vers une autre (si capacité)."""
    s = solution.copie()
    non_vides = [k for k, r in enumerate(s.routes) if r]
    if not non_vides:
        return s

    k1  = random.choice(non_vides)
    pos = random.randrange(len(s.routes[k1]))
    h   = s.routes[k1][pos]
    dem = demandes.get(h, 0)

    # Cherche un véhicule destinataire avec capacité suffisante
    charges = [sum(demandes.get(x, 0) for x in r) for r in s.routes]
    candidats = [k for k in range(len(s.routes)) if k != k1 and charges[k] + dem <= capacites[k]]

    if not candidats:
        return s

    k2     = random.choice(candidats)
    ins    = random.randint(0, len(s.routes[k2]))
    s.routes[k1].pop(pos)
    s.routes[k2].insert(ins, h)
    return s


def voisin_2opt(solution):
    """Inverse un segment de tournée pour défaire des croisements."""
    s = solution.copie()
    non_vides = [k for k, r in enumerate(s.routes) if len(r) >= 3]
    if not non_vides:
        return s

    k = random.choice(non_vides)
    L = s.routes[k]
    i = random.randrange(len(L) - 1)
    j = random.randint(i + 1, len(L) - 1)
    s.routes[k] = L[:i] + L[i:j+1][::-1] + L[j+1:]
    return s


def voisin_swap(solution, demandes, capacites):
    """Échange deux hôpitaux entre deux tournées différentes."""
    s = solution.copie()
    non_vides = [k for k, r in enumerate(s.routes) if r]
    if len(non_vides) < 2:
        return s

    k1, k2 = random.sample(non_vides, 2)
    p1 = random.randrange(len(s.routes[k1]))
    p2 = random.randrange(len(s.routes[k2]))
    h1, h2 = s.routes[k1][p1], s.routes[k2][p2]
    d1, d2 = demandes.get(h1, 0), demandes.get(h2, 0)

    ch1 = sum(demandes.get(x, 0) for x in s.routes[k1])
    ch2 = sum(demandes.get(x, 0) for x in s.routes[k2])

    if (ch1 - d1 + d2 <= capacites[k1]) and (ch2 - d2 + d1 <= capacites[k2]):
        s.routes[k1][p1] = h2
        s.routes[k2][p2] = h1

    return s


# ═══════════════════════════════════════════════════════════════
# 7. RECUIT SIMULÉ — BOUCLE PRINCIPALE
# ═══════════════════════════════════════════════════════════════

def recuit_simule(a_livrer, vehicules, dist_matrix,
                  T0=2000, Tmin=0.1, alpha=0.997, max_iter=10000):
    """
    Résout le VRPTW par métaheuristique Recuit Simulé.

    À chaque itération :
      1. Génère un voisin via un opérateur aléatoire
      2. Calcule ΔE = coût(voisin) - coût(courant)
      3. Accepte si ΔE < 0 ou avec proba exp(-ΔE/T) (critère Metropolis)
      4. Refroidit : T ← alpha·T

    Returns: (meilleure_solution, meilleur_coût)
    """
    sol_courante, capacites, depot_ids = solution_initiale(a_livrer, vehicules)

    demandes  = dict(zip(a_livrer['hopital_id'].astype(int), a_livrer['demande_m3']))
    critiques = set(a_livrer[a_livrer['est_critique']]['hopital_id'].astype(int))

    def cout(s):
        return calculer_cout(s, demandes, capacites, dist_matrix, depot_ids, critiques)

    cout_courant  = cout(sol_courante)
    sol_meilleure = sol_courante.copie()
    cout_meilleur = cout_courant
    T             = T0

    log.info(f"Recuit Simulé démarré — T0={T0}, alpha={alpha}, {max_iter} itérations")

    for iteration in range(1, max_iter + 1):
        # Choix aléatoire de l'opérateur de voisinage
        op = random.random()
        if   op < 0.40: candidate = voisin_relocate(sol_courante, demandes, capacites)
        elif op < 0.70: candidate = voisin_2opt(sol_courante)
        else:           candidate = voisin_swap(sol_courante, demandes, capacites)

        cout_candidat = cout(candidate)
        delta         = cout_candidat - cout_courant

        # Critère d'acceptation de Metropolis
        if delta < 0 or random.random() < math.exp(-delta / T):
            sol_courante  = candidate
            cout_courant  = cout_candidat
            if cout_courant < cout_meilleur:
                sol_meilleure = sol_courante.copie()
                cout_meilleur = cout_courant

        # Refroidissement géométrique
        T *= alpha

        if iteration % 2000 == 0:
            log.info(f"Itération {iteration:5d} | T={T:.2f} | coût={cout_courant:.1f} | meilleur={cout_meilleur:.1f}")

    log.info(f"Recuit Simulé terminé — Meilleur coût : {cout_meilleur:.1f}")
    return sol_meilleure, cout_meilleur, capacites, depot_ids, demandes


# ═══════════════════════════════════════════════════════════════
# 8. CONVERSION DE LA SOLUTION EN DATAFRAMES
# ═══════════════════════════════════════════════════════════════

def solution_to_dataframes(solution, a_livrer, vehicules, chauffeurs,
                            dist_matrix, depot_ids, demandes, date_sim):
    """Convertit la Solution objet en deux DataFrames exportables (CSV)."""
    hop_info = a_livrer.set_index('hopital_id')
    fact_tournees   = []
    fact_livraisons = []

    chauffeurs_actifs = chauffeurs.head(len(vehicules))

    for k, route in enumerate(solution.routes):
        if not route:
            continue

        veh   = vehicules.iloc[k]
        chauf = chauffeurs_actifs.iloc[k] if k < len(chauffeurs_actifs) else chauffeurs.iloc[0]
        depot_id   = int(depot_ids[k])
        depot_node = f"D{depot_id}"
        tournee_id = f"T{str(date_sim).replace('-','')}-{k+1:02d}"

        # Calcul des métriques de tournée
        charge         = sum(demandes.get(h, 0) for h in route)
        taux_rempl     = round(charge / veh['capacite_m3'] * 100, 1)
        noeuds         = [depot_node] + [f"H{h}" for h in route] + [depot_node]
        distance_tot   = sum(dist_matrix.get((noeuds[i], noeuds[i+1]), 0) for i in range(len(noeuds)-1))
        nb_critiques   = sum(1 for h in route if h in set(a_livrer[a_livrer['est_critique']]['hopital_id'].astype(int)))

        heure_dep = datetime.strptime("06:00", "%H:%M")
        heure_cur = heure_dep + timedelta(minutes=30)  # temps de chargement

        fact_tournees.append({
            'date'                  : str(date_sim),
            'tournee_id'            : tournee_id,
            'vehicule_id'           : int(veh['vehicule_id']),
            'chauffeur_id'          : int(chauf['chauffeur_id']),
            'nom_chauffeur'         : chauf['nom_chauffeur'],
            'depot_id'              : depot_id,
            'nb_hopitaux'           : len(route),
            'nb_hopitaux_critiques' : nb_critiques,
            'distance_totale_km'    : round(distance_tot, 2),
            'charge_totale_m3'      : round(charge, 0),
            'taux_remplissage_pct'  : taux_rempl,
            'temps_total_min'       : round(distance_tot / 35 * 60 + len(route) * 20, 0),
            'heure_depart'          : heure_dep.strftime("%H:%M"),
            'heure_retour_estimee'  : (heure_dep + timedelta(minutes=distance_tot/35*60 + len(route)*20 + 30)).strftime("%H:%M"),
            'cout_optimisation'     : round(distance_tot * 2.5 + len(route) * 15, 2),
        })

        # Détail des livraisons
        for pos, h in enumerate(route):
            hi = hop_info.loc[h] if h in hop_info.index else None
            nom_hop = hi['nom_hopital'] if hi is not None else f"H{h}"
            dep_node = noeuds[pos]
            arr_node = noeuds[pos + 1]
            dist_prev = dist_matrix.get((dep_node, arr_node), 0)
            heure_arr = heure_cur + timedelta(minutes=dist_prev / 35 * 60)
            heure_dep_liv = heure_arr + timedelta(minutes=20)
            heure_cur = heure_dep_liv

            fact_livraisons.append({
                'date'                       : str(date_sim),
                'livraison_id'               : f"L{str(date_sim).replace('-','')}-{k+1:02d}-{pos+1:02d}",
                'tournee_id'                 : tournee_id,
                'position_dans_tournee'      : pos + 1,
                'hopital_id'                 : int(h),
                'nom_hopital'                : nom_hop,
                'chauffeur_id'               : int(chauf['chauffeur_id']),
                'vehicule_id'                : int(veh['vehicule_id']),
                'produit_id'                 : 1,
                'quantite_livree_m3'         : demandes.get(h, 0),
                'est_critique'               : h in set(a_livrer[a_livrer['est_critique']]['hopital_id'].astype(int)),
                'heure_arrivee'              : heure_arr.strftime("%H:%M"),
                'heure_depart'               : heure_dep_liv.strftime("%H:%M"),
                'duree_livraison_min'        : 20,
                'distance_depuis_precedent_km': round(dist_prev, 2),
                'dans_fenetre_horaire'       : heure_arr.hour < 14,
            })

    return pd.DataFrame(fact_tournees), pd.DataFrame(fact_livraisons)


# ═══════════════════════════════════════════════════════════════
# 9. POINT D'ENTRÉE PRINCIPAL
# ═══════════════════════════════════════════════════════════════

if __name__ == '__main__':
    date_sim = date.today()
    seed     = int(date_sim.strftime('%Y%m%d'))

    log.info(f"=== VRPTW O2 IDF — {date_sim} ===")
    hopitaux, depots, vehicules, chauffeurs, distances = charger_donnees()
    dist_matrix = build_distance_matrix(distances)

    stocks_df, a_livrer = generer_stocks_du_jour(hopitaux, vehicules, date_sim, seed)

    solution, cout_final, capacites, depot_ids, demandes = recuit_simule(
        a_livrer, vehicules, dist_matrix,
        T0=2000, Tmin=0.1, alpha=0.997, max_iter=10000
    )

    fact_t, fact_l = solution_to_dataframes(
        solution, a_livrer, vehicules, chauffeurs,
        dist_matrix, depot_ids, demandes, date_sim
    )

    date_str = str(date_sim)
    stocks_df.to_csv(os.path.join(DAILY, f'fact_stocks_{date_str}.csv'), index=False)
    fact_t.to_csv(os.path.join(DAILY, f'fact_tournees_{date_str}.csv'), index=False)
    fact_l.to_csv(os.path.join(DAILY, f'fact_livraisons_{date_str}.csv'), index=False)

    log.info(f"\n{'='*50}")
    log.info(f"Résultats : {len(fact_t)} tournées, {len(fact_l)} livraisons")
    log.info(f"Hôpitaux livrés : {fact_t['nb_hopitaux'].sum()} / {len(a_livrer)}")
    log.info(f"Critiques couverts : {fact_t['nb_hopitaux_critiques'].sum()}")
    log.info(f"Taux remplissage moyen : {fact_t['taux_remplissage_pct'].mean():.1f}%")
    log.info(f"Distance totale : {fact_t['distance_totale_km'].sum():.1f} km")
    log.info(f"CSV exportés dans daily_tournees/")
