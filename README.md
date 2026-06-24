# Optimisation des Tournées de Livraison d'Oxygène Médical — VRPTW · Fabric · Power BI

**Un pipeline data de bout en bout : du modèle mathématique au tableau de bord décisionnel.**

> *HADDADOU Mahdi Sofiane — Consultant BI & Ingénieur en Recherche Opérationnelle*  
> *OptimData Solutions — Make your data speaks.*

---

## 🎯 Présentation du projet

Ce projet démontre l'intégration bout-en-bout d'un algorithme d'optimisation combinatoire dans une chaîne décisionnelle BI moderne. Il modélise et résout le problème de tournées de véhicules avec fenêtres de temps (VRPTW) pour la livraison d'oxygène médical aux hôpitaux d'Île-de-France.

**Ce que ce projet combine :**
- **Recherche Opérationnelle** : modèle VRPTW, métaheuristique Recuit Simulé
- **Data Engineering** : Python, Microsoft Fabric, architecture Médaillon Bronze→Silver→Gold
- **Business Intelligence** : Power BI Direct Lake, 6 pages de reporting, DAX

---

## 🏗️ Architecture

```
VM Proxmox (Windows 10)              Microsoft Fabric                 Power BI
06:00 — Génération + RO    →    06:30 — Pipeline Médaillon    →    07:00 — Rapport
generer_dimensions.py             LH_Bronze_O2 (CSV bruts)          6 pages Direct Lake
vrptw_recuit_simule.py            LH_Silver_O2 (Delta nettoyé)      KPIs, Carte, Perf.
run_nightly_o2.py                 LH_Gold_O2 (5 tables Gold)
       │
   azcopy → OneLake
```

---

## 📁 Structure du dépôt

```
├── index.html              Site GitHub Pages interactif
├── style.css               Styles (thème médical, responsive)
├── app.js                  Interactions + visualiseur Recuit Simulé live
├── Projet_O2_VRPTW_Fabric_PowerBI.docx    Documentation complète (29 pages)
├── scripts/
│   ├── generer_dimensions.py   Génération des 6 dimensions + matrice Haversine
│   ├── vrptw_recuit_simule.py  Solveur VRPTW par Recuit Simulé
│   └── run_nightly_o2.py       Orchestrateur quotidien + upload OneLake
└── notebooks/
    ├── NB_Bronze_to_Silver_O2.py   Notebook Fabric : nettoyage et typage
    ├── NB_Silver_to_Gold_O2.py     Notebook Fabric : agrégation analytique
    └── NB_Register_Gold_Tables.py  Notebook Fabric : enregistrement tables dbo
```

---

## 🚀 Reproduire le projet

### 1. Prérequis

- Python 3.9+ avec pip
- Accès à Microsoft Fabric (licence développeur suffisante)
- azcopy 10.x
- Power BI Desktop + licence Pro

```bash
pip install pandas numpy python-dateutil
```

### 2. Génération des dimensions (une seule fois)

```bash
cd scripts
python generer_dimensions.py
# Crée le dossier dimensions/ avec les 6 CSV de référence
```

### 3. Tester le solveur manuellement

```bash
python vrptw_recuit_simule.py
# Lance une optimisation sur la date du jour
# Résultat attendu : 23 hôpitaux livrés, 6 critiques couverts, ≈28s
```

### 4. Authentification azcopy vers OneLake

```bash
azcopy login --tenant-id VOTRE-TENANT.onmicrosoft.com
# Suivre le lien devicelogin affiché
```

### 5. Lancer le pipeline complet

```bash
python run_nightly_o2.py
# Génère → optimise → exporte CSV → upload OneLake
```

### 6. Planifier la tâche Windows (06h00 chaque matin)

```batch
schtasks /create /tn "O2 IDF Nightly VRP" ^
  /tr "C:\chemin\run_nightly_o2.bat" ^
  /sc DAILY /st 06:00 /ru VOTRE_USER /rp * /f
```

### 7. Configurer le pipeline Fabric

Dans Fabric :
1. Créer 3 Lakehouses : `LH_Bronze_O2`, `LH_Silver_O2`, `LH_Gold_O2`
2. Importer les notebooks depuis `notebooks/`
3. Créer un pipeline `PL_O2_Bronze_to_Gold` avec les 3 activités en séquence
4. Planifier à 06h30

### 8. Connecter Power BI

- Accueil → Obtenir les données → Microsoft Fabric → Entrepôts
- Sélectionner le SQL analytics endpoint de `LH_Gold_O2`
- Charger les 5 tables Gold (schéma `dbo`)

---

## 📐 Le modèle mathématique

Le problème est modélisé comme un graphe orienté pondéré **G = (V, E)** où :
- **V** = dépôts ∪ hôpitaux
- **E** = trajets possibles, pondérés par la distance Haversine × 1,30

**Fonction objectif :**
```
min Z = α·Σcᵢⱼxᵢⱼₖ + β·|K_actifs| + γ·P
```
avec α=1 (distance), β=500 (coût véhicule), γ=300 (pénalité priorité).

**Contraintes :** visite unique, conservation du flux, capacité, retour dépôt, fenêtres de temps.

---

## 🔥 Le Recuit Simulé

Métaheuristique inspirée du recuit métallurgique. À chaque itération :
1. Génère un voisin (relocate / 2-opt / swap)
2. Calcule ΔE = coût(voisin) - coût(courant)
3. Accepte si ΔE < 0, sinon avec probabilité exp(-ΔE/T)
4. Refroidit : T ← α·T (α = 0.997)

Paramètres : T₀=2000, Tmin=0.1, α=0.997, 10 000 itérations.

---

## 📊 Résultats obtenus

| Indicateur | Valeur |
|---|---|
| Hôpitaux livrés | 23 (dont 6 critiques, tous couverts) |
| Tournées actives | 6 sur 8 véhicules disponibles |
| Taux remplissage moyen | 94,2 % |
| Distance totale | ≈ 475 km |
| Temps de calcul | ≈ 28 secondes |

---

## 🔮 Perspectives Data Science

La prochaine évolution du pipeline ajoutera une brique prédictive :
1. **Prévision de consommation** (Prophet / LSTM) pour anticiper les ruptures
2. **Optimisation prédictive** sur horizon glissant
3. **Détection d'anomalies** de consommation

---

## 📄 Documentation

La documentation technique complète (29 pages) est disponible dans ce dépôt : [`Projet_O2_VRPTW_Fabric_PowerBI.docx`](./Projet_O2_VRPTW_Fabric_PowerBI.docx)

Elle couvre : modèle mathématique, Recuit Simulé, code Python détaillé, architecture Fabric, rapport Power BI, valeur ajoutée RO↔BI, perspectives Data Science.

---

*HADDADOU Mahdi Sofiane · Consultant BI & Ingénieur en Recherche Opérationnelle · OptimData Solutions*
