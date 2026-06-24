"""
generer_dimensions.py
=====================
Génère les 6 dimensions du projet O2 IDF VRPTW :
  - dim_hopitaux.csv     : 30 hôpitaux IDF avec coordonnées GPS réelles
  - dim_depots.csv       : 3 dépôts d'oxygène
  - dim_vehicules.csv    : 8 camions-citernes
  - dim_chauffeurs.csv   : 12 chauffeurs
  - dim_produits.csv     : 5 références O2
  - dim_distances.csv    : matrice des distances Haversine (coef urbain ×1.30)

HADDADOU Mahdi Sofiane — Consultant BI & Ingénieur en Recherche Opérationnelle
OptimData Solutions — Make your data speaks.
"""

import pandas as pd
import numpy as np
from math import radians, sin, cos, sqrt, atan2
from itertools import product
import os

OUTPUT = os.path.join(os.path.dirname(__file__), '..', 'dimensions')
os.makedirs(OUTPUT, exist_ok=True)

# ── Formule de Haversine ──────────────────────────────────────────────────────
def haversine(lat1, lon1, lat2, lon2):
    """Distance orthodromique entre deux points GPS (km)."""
    R = 6371
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return round(R * 2 * atan2(sqrt(a), sqrt(1 - a)), 2)

# ── 1. Hôpitaux IDF (coordonnées GPS réelles) ────────────────────────────────
hopitaux = [
    (1,"AP-HP Lariboisière","Paris","75",48.8808,2.3553,15000,20,180,2200),
    (2,"AP-HP Bichat","Paris","75",48.8738,2.3654,12000,18,150,1800),
    (3,"AP-HP Beaujon","Clichy","92",48.8978,2.3299,10000,22,120,1500),
    (4,"AP-HP Pitié-Salpêtrière","Paris","75",48.8394,2.3640,25000,15,300,3500),
    (5,"AP-HP Cochin","Paris","75",48.8456,2.3157,18000,20,220,2800),
    (6,"AP-HP Necker","Paris","75",48.8360,2.3396,14000,18,170,2100),
    (7,"AP-HP Hôtel-Dieu","Paris","75",48.8530,2.3488,8000,25,100,1200),
    (8,"AP-HP Saint-Antoine","Paris","75",48.8667,2.4010,13000,20,160,2000),
    (9,"AP-HP Tenon","Paris","75",48.8487,2.3889,9000,22,110,1400),
    (10,"AP-HP Trousseau","Paris","75",48.8456,2.3956,7500,25,90,1100),
    (11,"CH Marc Jacquet","Melun","77",48.7833,2.4500,11000,20,135,1650),
    (12,"CH Gonesse","Gonesse","95",48.9369,2.3572,9500,22,115,1400),
    (13,"CH Aulnay-sous-Bois","Aulnay","93",48.9022,2.4833,10500,20,130,1550),
    (14,"CH Robert Ballanger","Aulnay","93",48.9333,2.5167,8500,22,105,1300),
    (15,"AP-HP Avicenne","Bobigny","93",48.8667,2.4500,12000,18,145,1750),
    (16,"CH André Mignot","Versailles","78",48.7981,2.2617,14000,20,170,2100),
    (17,"CH Pontoise","Pontoise","95",48.9236,2.2583,10000,22,120,1500),
    (18,"CH Argenteuil","Argenteuil","95",48.8667,2.2167,11000,20,135,1650),
    (19,"CH Longjumeau","Longjumeau","91",48.7917,2.2583,8000,25,95,1150),
    (20,"CHU Bicêtre","Le Kremlin","94",48.8333,2.2333,20000,15,240,3000),
    (21,"CH Sud Francilien","Corbeil","91",48.6167,2.4667,15000,20,180,2200),
    (22,"CH Orsay","Orsay","91",48.6981,2.2967,7500,25,90,1100),
    (23,"CH Juvisy","Juvisy","91",48.6917,2.3833,8500,22,100,1250),
    (24,"CH Melun","Melun","77",48.5417,2.6583,12000,20,145,1750),
    (25,"CH Fontainebleau","Fontainebleau","77",48.4081,2.7017,9000,22,110,1350),
    (26,"CH Gonesse Nord","Sarcelles","95",49.0500,2.0833,9500,22,115,1400),
    (27,"CH Montmorency","Montmorency","95",48.9500,2.2500,8000,25,95,1150),
    (28,"CH Poissy","Poissy","78",48.8000,2.1167,11000,20,135,1650),
    (29,"CH Mantes","Mantes-la-Jolie","78",48.9333,2.0500,10000,22,120,1500),
    (30,"CH Dreux","Dreux","28",48.9917,1.7167,8500,22,100,1250),
]

df_hop = pd.DataFrame(hopitaux, columns=[
    'hopital_id','nom_hopital','ville','departement',
    'latitude','longitude',
    'capacite_cuve_m3','seuil_critique_pct',
    'frequence_livraison_jours','consommation_journaliere_m3'
])
df_hop.to_csv(os.path.join(OUTPUT, 'dim_hopitaux.csv'), index=False)
print(f"✅ dim_hopitaux.csv — {len(df_hop)} lignes")

# ── 2. Dépôts ─────────────────────────────────────────────────────────────────
depots = [
    (1,"Dépôt Gennevilliers","Gennevilliers","92",48.9167,2.3000,200000,4),
    (2,"Dépôt Moissy-Cramayel","Moissy-Cramayel","77",48.6167,2.5833,180000,3),
    (3,"Dépôt Cergy","Cergy","95",49.0333,2.0667,150000,1),
]
df_dep = pd.DataFrame(depots, columns=[
    'depot_id','nom_depot','ville','departement',
    'latitude','longitude','capacite_stock_m3','nb_vehicules'
])
df_dep.to_csv(os.path.join(OUTPUT, 'dim_depots.csv'), index=False)
print(f"✅ dim_depots.csv — {len(df_dep)} lignes")

# ── 3. Véhicules ──────────────────────────────────────────────────────────────
vehicules = [
    (1,"V001",1,15000,500,28.0),(2,"V002",1,12000,450,26.5),
    (3,"V003",1,10000,400,25.0),(4,"V004",2,15000,500,28.0),
    (5,"V005",2,12000,450,26.5),(6,"V006",2,8000,350,22.0),
    (7,"V007",3,12000,450,26.5),(8,"V008",3,10000,400,25.0),
]
df_veh = pd.DataFrame(vehicules, columns=[
    'vehicule_id','immatriculation','depot_id',
    'capacite_m3','distance_max_km','conso_100km'
])
df_veh.to_csv(os.path.join(OUTPUT, 'dim_vehicules.csv'), index=False)
print(f"✅ dim_vehicules.csv — {len(df_veh)} lignes")

# ── 4. Chauffeurs ─────────────────────────────────────────────────────────────
chauffeurs = [
    (1,"Karim Benali",1,1,"06:00-15:00"),
    (2,"Pierre Moreau",1,2,"06:00-15:00"),
    (3,"Fatima Zahra",1,3,"06:00-15:00"),
    (4,"Ahmed Mansouri",2,4,"06:00-15:00"),
    (5,"Sophie Durand",2,5,"06:00-15:00"),
    (6,"Thomas Leroy",2,6,"06:00-15:00"),
    (7,"Marie Nguyen",3,7,"06:00-15:00"),
    (8,"Julien Martin",3,8,"06:00-15:00"),
    (9,"Isabelle Bernard",1,1,"07:00-16:00"),
    (10,"Romain Petit",2,4,"07:00-16:00"),
    (11,"Camille Simon",3,7,"07:00-16:00"),
    (12,"Nicolas Dubois",2,5,"07:00-16:00"),
]
df_chauf = pd.DataFrame(chauffeurs, columns=[
    'chauffeur_id','nom_chauffeur','depot_id','vehicule_id','plage_horaire'
])
df_chauf.to_csv(os.path.join(OUTPUT, 'dim_chauffeurs.csv'), index=False)
print(f"✅ dim_chauffeurs.csv — {len(df_chauf)} lignes")

# ── 5. Produits ───────────────────────────────────────────────────────────────
produits = [
    (1,"O2 Liquide Bulk","O2-BLK","Oxygène liquide cryogénique en vrac","m3","medicament"),
    (2,"O2 Gazeux HP","O2-GAZ","Oxygène gazeux haute pression","m3","medicament"),
    (3,"O2 Médical 99.5%","O2-MED","Grade médical certifié","m3","medicament"),
    (4,"Azote Liquide","N2-LIQ","Pour refroidissement cuves","m3","technique"),
    (5,"Air Médical","AIR-MED","Mélange O2/N2 médical","m3","medicament"),
]
df_prod = pd.DataFrame(produits, columns=[
    'produit_id','nom_produit','code_produit','description','unite','categorie'
])
df_prod.to_csv(os.path.join(OUTPUT, 'dim_produits.csv'), index=False)
print(f"✅ dim_produits.csv — {len(df_prod)} lignes")

# ── 6. Matrice des distances (Haversine × 1.30) ───────────────────────────────
# Nœuds : D1, D2, D3 (dépôts) + H1..H30 (hôpitaux)
nodes = {}
for _, r in df_dep.iterrows():
    nodes[f"D{r['depot_id']}"] = (r['latitude'], r['longitude'])
for _, r in df_hop.iterrows():
    nodes[f"H{r['hopital_id']}"] = (r['latitude'], r['longitude'])

rows = []
for (id1, (lat1,lon1)), (id2, (lat2,lon2)) in product(nodes.items(), nodes.items()):
    if id1 == id2:
        continue
    d_air = haversine(lat1, lon1, lat2, lon2)
    d_route = round(d_air * 1.30, 2)
    t_min = round(d_route / 35 * 60, 0)
    rows.append({
        'noeud_origine': id1, 'noeud_destination': id2,
        'distance_air_km': d_air,
        'distance_route_km': d_route,
        'temps_trajet_min': t_min
    })

df_dist = pd.DataFrame(rows)
df_dist.to_csv(os.path.join(OUTPUT, 'dim_distances.csv'), index=False)
print(f"✅ dim_distances.csv — {len(df_dist)} lignes ({len(nodes)} nœuds)")
print("\n✅ Toutes les dimensions générées dans le dossier dimensions/")
