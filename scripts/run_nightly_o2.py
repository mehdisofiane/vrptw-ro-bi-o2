"""
run_nightly_o2.py
=================
Orchestrateur quotidien du pipeline O2 IDF.
Lance chaque matin à 06:00 via tâche planifiée Windows.

Étapes :
  1. Chargement des dimensions
  2. Génération des stocks du jour
  3. Optimisation VRPTW par Recuit Simulé
  4. Export des 3 CSV (fact_stocks, fact_tournees, fact_livraisons)
  5. Upload vers OneLake (Fabric Bronze) via azcopy

HADDADOU Mahdi Sofiane — Consultant BI & Ingénieur en Recherche Opérationnelle
"""

import os
import sys
import subprocess
import logging
from datetime import date
from pathlib import Path

# Ajouter le dossier scripts au path
sys.path.insert(0, str(Path(__file__).parent))

from vrptw_recuit_simule import (
    charger_donnees, build_distance_matrix,
    generer_stocks_du_jour, recuit_simule, solution_to_dataframes
)

# ── Configuration ─────────────────────────────────────────────
BASE     = Path(__file__).parent.parent
DAILY    = BASE / 'daily_tournees'
LOGS     = BASE / 'logs'
AZCOPY   = r"C:\tools\azcopy\azcopy.exe"
ONELAKE  = (
    "https://onelake.dfs.fabric.microsoft.com"
    "/O2_IDF_Pipeline/LH_Bronze_O2.Lakehouse/Files/daily_tournees/"
)

os.makedirs(DAILY, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

# ── Logging ───────────────────────────────────────────────────
today_str = str(date.today())
log_file  = LOGS / f"run_o2_{today_str}.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s — %(levelname)s — %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)


def upload_onelake(date_str):
    """Upload les CSV du jour vers le Lakehouse Bronze via azcopy."""
    pattern = str(DAILY / f'*{date_str}*')
    cmd = [
        AZCOPY, 'copy', pattern, ONELAKE,
        '--trusted-microsoft-suffixes=onelake.dfs.fabric.microsoft.com',
        '--overwrite=true',
        '--log-level=ERROR',
    ]
    log.info("Upload OneLake démarré...")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode == 0:
        log.info("Upload OneLake réussi")
    else:
        log.warning(f"azcopy returncode={result.returncode}")
        if result.stderr:
            log.warning(result.stderr[:300])


def run():
    """Point d'entrée principal — pipeline complet."""
    log.info("=" * 60)
    log.info(f"PIPELINE O2 IDF — {today_str}")
    log.info("=" * 60)

    # 1. Chargement des dimensions
    log.info("[1/5] Chargement des dimensions...")
    hopitaux, depots, vehicules, chauffeurs, distances = charger_donnees()
    dist_matrix = build_distance_matrix(distances)
    log.info(f"  -> {len(hopitaux)} hôpitaux, {len(vehicules)} véhicules, {len(distances)} arcs")

    # 2. Génération des stocks du jour
    log.info("[2/5] Génération des stocks du jour...")
    date_sim = date.today()
    seed     = int(date_sim.strftime('%Y%m%d'))
    stocks_df, a_livrer = generer_stocks_du_jour(hopitaux, vehicules, date_sim, seed)
    log.info(f"  -> {len(a_livrer)} hôpitaux à livrer, "
             f"{a_livrer['est_critique'].sum()} critiques, "
             f"demande totale = {a_livrer['demande_m3'].sum():.0f} m³")

    # 3. Optimisation Recuit Simulé
    log.info("[3/5] Optimisation VRPTW par Recuit Simulé...")
    solution, cout_final, capacites, depot_ids, demandes = recuit_simule(
        a_livrer, vehicules, dist_matrix,
        T0=2000, Tmin=0.1, alpha=0.997, max_iter=10000
    )
    log.info(f"  -> Coût final : {cout_final:.1f}")

    # 4. Conversion et export CSV
    log.info("[4/5] Export des CSV...")
    fact_t, fact_l = solution_to_dataframes(
        solution, a_livrer, vehicules, chauffeurs,
        dist_matrix, depot_ids, demandes, date_sim
    )

    f_stocks   = DAILY / f'fact_stocks_{today_str}.csv'
    f_tournees = DAILY / f'fact_tournees_{today_str}.csv'
    f_livr     = DAILY / f'fact_livraisons_{today_str}.csv'

    stocks_df.to_csv(f_stocks, index=False)
    fact_t.to_csv(f_tournees, index=False)
    fact_l.to_csv(f_livr, index=False)

    log.info(f"  -> fact_stocks    : {len(stocks_df)} lignes")
    log.info(f"  -> fact_tournees  : {len(fact_t)} lignes")
    log.info(f"  -> fact_livraisons: {len(fact_l)} lignes")

    # 5. Upload OneLake
    log.info("[5/5] Upload vers OneLake (Fabric Bronze)...")
    if Path(AZCOPY).exists():
        upload_onelake(today_str)
    else:
        log.warning(f"azcopy introuvable à {AZCOPY} — upload ignoré (test local)")

    # Résumé
    log.info("=" * 60)
    log.info("RÉSUMÉ :")
    log.info(f"  Tournées       : {len(fact_t)}")
    log.info(f"  Hôpitaux livrés: {fact_t['nb_hopitaux'].sum()}")
    log.info(f"  Critiques OK   : {fact_t['nb_hopitaux_critiques'].sum()}")
    log.info(f"  Remplissage moy: {fact_t['taux_remplissage_pct'].mean():.1f}%")
    log.info(f"  Distance totale: {fact_t['distance_totale_km'].sum():.1f} km")
    log.info("PIPELINE TERMINÉ AVEC SUCCÈS")
    log.info("=" * 60)


if __name__ == '__main__':
    run()
