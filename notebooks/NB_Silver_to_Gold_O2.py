# NB_Silver_to_Gold_O2.py
# ========================
# Notebook Microsoft Fabric (PySpark)
# Lit les tables Silver et produit 5 tables Gold analytiques.
#
# Tables Gold produites :
#   - gold_kpi_journalier    : KPIs synthèse du jour (1 ligne/jour)
#   - gold_perf_chauffeurs   : performance par chauffeur (6 lignes/jour)
#   - gold_stocks_hopitaux   : stocks et alertes (30 lignes/jour)
#   - gold_livraisons_detail : détail livraisons (23 lignes/jour)
#   - gold_perf_depots       : performance par dépôt (2-3 lignes/jour)
#
# HADDADOU Mahdi Sofiane — Consultant BI & Ingénieur en Recherche Opérationnelle

from pyspark.sql.functions import *
from pyspark.sql.types import *

SILVER = "abfss://O2_IDF_Pipeline@onelake.dfs.fabric.microsoft.com/LH_Silver_O2.Lakehouse/Tables"
GOLD   = "abfss://O2_IDF_Pipeline@onelake.dfs.fabric.microsoft.com/LH_Gold_O2.Lakehouse/Tables"

# ── Chargement Silver ─────────────────────────────────────────
fact_stocks     = spark.read.format("delta").load(f"{SILVER}/fact_stocks")
fact_tournees   = spark.read.format("delta").load(f"{SILVER}/fact_tournees")
fact_livraisons = spark.read.format("delta").load(f"{SILVER}/fact_livraisons")
dim_hopitaux    = spark.read.format("delta").load(f"{SILVER}/dim_hopitaux")
dim_vehicules   = spark.read.format("delta").load(f"{SILVER}/dim_vehicules")
dim_chauffeurs  = spark.read.format("delta").load(f"{SILVER}/dim_chauffeurs")
dim_depots      = spark.read.format("delta").load(f"{SILVER}/dim_depots")

# ── Gold 1 : KPIs journaliers ─────────────────────────────────
gold_kpi = fact_tournees.groupBy("date").agg(
    countDistinct("tournee_id")          .alias("nb_tournees"),
    countDistinct("vehicule_id")         .alias("nb_vehicules_actifs"),
    countDistinct("chauffeur_id")        .alias("nb_chauffeurs_actifs"),
    sum("nb_hopitaux")                   .alias("total_hopitaux_livres"),
    sum("nb_hopitaux_critiques")         .alias("total_critiques_livres"),
    round(sum("distance_totale_km"),2)   .alias("distance_totale_km"),
    round(avg("distance_totale_km"),2)   .alias("distance_moyenne_tournee"),
    sum("charge_totale_m3")              .alias("volume_total_livre_m3"),
    round(avg("taux_remplissage_pct"),1) .alias("taux_remplissage_moyen_pct"),
    sum("temps_total_min")               .alias("temps_total_min"),
).join(
    fact_stocks.groupBy("date").agg(
        sum(when(col("est_critique"),1).otherwise(0)).alias("nb_hopitaux_critiques"),
        round(avg("stock_pct"),1)                    .alias("stock_moyen_pct"),
        round(avg("autonomie_jours"),1)              .alias("autonomie_moyenne_jours"),
    ), "date", "left"
).orderBy("date")

gold_kpi.write.format("delta").mode("overwrite") \
    .option("overwriteSchema","true").save(f"{GOLD}/gold_kpi_journalier")
gold_kpi.write.format("delta").mode("overwrite") \
    .option("overwriteSchema","true").saveAsTable("gold_kpi_journalier")
print(f"✅ gold_kpi_journalier — {gold_kpi.count()} lignes")

# ── Gold 2 : Performance chauffeurs ──────────────────────────
gold_chauf = fact_tournees \
    .select("date","tournee_id","chauffeur_id","depot_id",
            "nb_hopitaux","nb_hopitaux_critiques",
            "distance_totale_km","charge_totale_m3",
            "taux_remplissage_pct","temps_total_min") \
    .join(dim_chauffeurs.select("chauffeur_id","nom_chauffeur","depot_id"),"chauffeur_id") \
    .join(dim_depots.select("depot_id","nom_depot"),"depot_id") \
    .groupBy("date","chauffeur_id","nom_chauffeur","nom_depot").agg(
        count("tournee_id")                  .alias("nb_tournees"),
        sum("nb_hopitaux")                   .alias("nb_hopitaux_livres"),
        sum("nb_hopitaux_critiques")         .alias("nb_critiques_livres"),
        round(sum("distance_totale_km"),2)   .alias("distance_totale_km"),
        sum("charge_totale_m3")              .alias("volume_livre_m3"),
        round(avg("taux_remplissage_pct"),1) .alias("taux_remplissage_moyen_pct"),
        round(avg("temps_total_min"),0)      .alias("temps_moyen_min"),
    ).orderBy("date","nom_chauffeur")

gold_chauf.write.format("delta").mode("overwrite") \
    .option("overwriteSchema","true").save(f"{GOLD}/gold_perf_chauffeurs")
gold_chauf.write.format("delta").mode("overwrite") \
    .option("overwriteSchema","true").saveAsTable("gold_perf_chauffeurs")
print(f"✅ gold_perf_chauffeurs — {gold_chauf.count()} lignes")

# ── Gold 3 : Stocks hôpitaux ──────────────────────────────────
gold_stocks = fact_stocks \
    .select("date","hopital_id","stock_actuel_m3","stock_pct",
            "est_critique","demande_m3","autonomie_jours","priorite") \
    .join(dim_hopitaux.select(
        "hopital_id","nom_hopital","ville","departement",
        "capacite_cuve_m3","consommation_journaliere_m3","seuil_critique_pct"),
        "hopital_id") \
    .withColumn("taux_remplissage_cuve_pct",
        round(col("stock_actuel_m3")/col("capacite_cuve_m3")*100,1)) \
    .withColumn("niveau_alerte",
        when(col("est_critique"),"CRITIQUE")
        .when(col("priorite")==2,"URGENT")
        .otherwise("NORMAL")) \
    .orderBy("date","priorite","stock_pct")

gold_stocks.write.format("delta").mode("overwrite") \
    .option("overwriteSchema","true").save(f"{GOLD}/gold_stocks_hopitaux")
gold_stocks.write.format("delta").mode("overwrite") \
    .option("overwriteSchema","true").saveAsTable("gold_stocks_hopitaux")
print(f"✅ gold_stocks_hopitaux — {gold_stocks.count()} lignes")

# ── Gold 4 : Détail livraisons ────────────────────────────────
gold_liv = fact_livraisons \
    .select("date","tournee_id","livraison_id",
            "position_dans_tournee","hopital_id","nom_hopital",
            "chauffeur_id","vehicule_id","produit_id",
            "quantite_livree_m3","est_critique",
            "heure_arrivee","heure_depart","duree_livraison_min",
            "distance_depuis_precedent_km","dans_fenetre_horaire") \
    .join(dim_hopitaux.select("hopital_id","ville","departement"),"hopital_id") \
    .join(fact_tournees.select(
        "tournee_id","taux_remplissage_pct",
        col("heure_depart").alias("heure_depart_depot"),
        col("heure_retour_estimee").alias("heure_retour")),"tournee_id") \
    .withColumn("statut_fenetre",
        when(col("dans_fenetre_horaire"),"Dans fenetre")
        .otherwise("Hors fenetre")) \
    .orderBy("date","tournee_id","position_dans_tournee")

gold_liv.write.format("delta").mode("overwrite") \
    .option("overwriteSchema","true").save(f"{GOLD}/gold_livraisons_detail")
gold_liv.write.format("delta").mode("overwrite") \
    .option("overwriteSchema","true").saveAsTable("gold_livraisons_detail")
print(f"✅ gold_livraisons_detail — {gold_liv.count()} lignes")

# ── Gold 5 : Performance dépôts ───────────────────────────────
gold_dep = fact_tournees \
    .join(dim_depots.select("depot_id","nom_depot","ville"),"depot_id") \
    .groupBy("date","depot_id","nom_depot","ville").agg(
        count("tournee_id")                  .alias("nb_tournees"),
        countDistinct("vehicule_id")         .alias("nb_vehicules_utilises"),
        sum("nb_hopitaux")                   .alias("nb_hopitaux_livres"),
        sum("nb_hopitaux_critiques")         .alias("nb_critiques_livres"),
        round(sum("distance_totale_km"),2)   .alias("distance_totale_km"),
        sum("charge_totale_m3")              .alias("volume_total_livre_m3"),
        round(avg("taux_remplissage_pct"),1) .alias("taux_remplissage_moyen_pct"),
        round(sum("cout_optimisation"),2)    .alias("cout_total_optimisation"),
    ).orderBy("date","depot_id")

gold_dep.write.format("delta").mode("overwrite") \
    .option("overwriteSchema","true").save(f"{GOLD}/gold_perf_depots")
gold_dep.write.format("delta").mode("overwrite") \
    .option("overwriteSchema","true").saveAsTable("gold_perf_depots")
print(f"✅ gold_perf_depots — {gold_dep.count()} lignes")

print("\n✅ Toutes les tables Gold générées et enregistrées !")
