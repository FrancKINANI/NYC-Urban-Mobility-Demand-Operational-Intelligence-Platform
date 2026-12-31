> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Corrections documentaires ciblées — 2026-12-15

**Objet :** corriger les incohérences résiduelles relevées lors du contrôle de cohérence, **sans trancher les décisions ouvertes D-01 à D-16** (qui restent à lire et arbitrer par le porteur du projet). Aucun code pipeline n'a été créé ; aucune exécution Docker/HDFS/Hadoop/MongoDB/Redis n'a été réalisée.

## 1. Corrections appliquées

### Livrable et états de fait

- `docs/cahier-des-charges.md` §14 : statuts ADR corrigés en **7 `Proposed`, ADR-007 `Accepted` pour le principe Redis obligatoire en démonstration, ADR-009 `Accepted` pour Docker** (au lieu de « 8 Proposed, ADR-009 Accepted »).
- `docs/cahier-des-charges.md` §15 : formulation de conclusion ajustée après corrections.
- **`docs/cahier-des-charges.pdf` régénéré le 2026-12-15** depuis le markdown corrigé, via `/tmp/opencode/build_cahier.py` et Chromium headless (25 pages). Vérifié par `pdftotext` : absence des formulations obsolètes « Redis optionnel », « non indispensable », « 3 mappers » ; présence des statuts ADR corrigés.
- `specs/001-core-analytics/quickstart.md` §1 : état local corrigé — 48 fichiers complets 2022–2025 dans `data/raw/yellow_taxi/`, total 2 773 818 293 octets, aucun `.part`, lookup dans `data/reference/`.
- `docs/03-data-feasibility-report.md` : phrase « les 48 fichiers n'ont pas été téléchargés intégralement » remplacée par la distinction vérification HTTP/footers/3 échantillons d'une part, téléchargement local complet ultérieur d'autre part (sans profilage complet).

### Contrats et définitions

- `contracts/redis-cache.md` et `docs/06-data-schemas-and-api.md` :
  - exemples de clés rendus conformes aux règles (endpoint = segment final de l'URL, granularité paramètre `granularity=hour`, paramètres triés alphabétiquement, valeurs en minuscules, `zone_id`, `model_version`) ;
  - règle de construction documentée à l'identique dans les deux documents ;
  - contrainte ajoutée pour l'invalidation : un même `dataset_version` republié avec un nouveau `run_id` exige suppression/invalidation des clés ou inclusion du `run_id` actif dans le namespace (mécanisme à trancher avec D-10).
- `docs/06-data-schemas-and-api.md` §1.1 : représentation temporelle clarifiée — type conceptuel `datetime`, sérialisation en chaîne ISO 8601 en heure locale sans offset + champ `timezone`, cohérente avec les exemples et les diagrammes ; politique de fuseau/DST laissée à D-06.
- `contracts/api.md` et `docs/06-data-schemas-and-api.md` : pagination `page` harmonisée dans la table des endpoints et la validation ; règle d'erreur précisée (400 format/hors plage, 404 zone inexistante dans le référentiel, 503 backend MongoDB indisponible ; Redis seul indisponible ne produit pas 503 et déclenche le fallback) ; valeurs par défaut/bornes exactes laissées à fixer avant implémentation.
- `docs/13-processing-and-parquet-analysis.md` : suppression de l'alternative « flux avec `is_valid` explicite » ; seule règle retenue : le flux d'échange ne contient que des trajets valides (`is_valid=true`), les rejets restent en quarantaine.
- `contracts/mapper-reducer-contracts.md` et `docs/13` §6 : exemple impossible « dropoff manquant pour OD » retiré ; rappel que les champs requis du schéma canonique (dont `dropoff_location_id`) sont bloquants et qu'un dropoff manquant n'est pas une ligne valide.
- `docs/09-testing-and-validation-criteria.md` : test de conversion aligné sur l'absence de lignes invalides dans le flux.
- `docs/02-problem-and-metrics.md`, `docs/04-data-plan-and-contracts.md`, `specs/001-core-analytics/data-model.md` : définition de `estimated_speed_mph` alignée — requise `duration_minutes > 0` **et** `trip_distance_mi` définie et `> 0`.

### Traçabilité, plan et roadmap

- `specs/001-core-analytics/tasks.md` § Dépendances : correspondance tâches → décisions réécrite précisément (T008→D-03, T009→D-01/D-16, T011→mesures D-05/D-06/D-14, T012→D-05/D-06, T013/T018/T019→D-13 ; T016→T010/T014 ; T021–T029 et T030 clarifiés).
- `specs/001-core-analytics/plan.md` : « V-01..V-12 » corrigé en **V-01..V-13**.
- `docs/09-testing-and-validation-criteria.md` : ligne V-13 replacée après V-12 dans l'ordre numérique.
- `docs/08-roadmap.md` : Redis ajouté au livrable du sprint S1 (compose dev incluant le service obligatoire de démonstration).
- `specs/001-core-analytics/analysis.md` : tâches principales ajustées pour FR-013, FR-021 et SC-006.
- `docs/README.md` et `README.md` : statut du PDF mis à jour et référence au présent rapport ajoutée.

## 2. Ce qui n'a pas été modifié

- **Aucune décision D-01 à D-16 n'a été tranchée ou requalifiée** ; les statuts du registre `docs/10-open-decisions-and-risks.md` restent ceux de la passe de cohérence (D-02 et rôle/déploiement Docker de D-10 déjà actés, le reste ouvert).
- **Diagrammes** : la règle de synchronisation décision → diagrammes et la matrice de traçabilité sont documentées dans `diagrams/README.md`. Dérive corrigée : le diagramme de séquence affichait `GET /analytics/demand?zone=161&from=…&to=…` ; il utilise désormais `zone_id` et `granularity=hour` (`GET /analytics/demand?zone_id=161&granularity=hour&…`), dans le SVG et dans `sources/cache-aside-sequence.candidate.json`. Les libellés `datetime` du modèle MongoDB restent cohérents avec la précision « type conceptuel `datetime`, sérialisé en ISO 8601 ». Lorsque les décisions seront prises (D-01, D-03, D-04, D-05, D-06, D-07, D-08, D-09, D-10, D-11, D-13, D-14, D-15), les sources JSON versionnées et les SVG correspondants devront être mis à jour ensemble selon la matrice, puis vérifiés. Les décisions ouvertes restent explicitement marquées `TBD`/`ouverte` dans les diagrammes.
- Les changements non commités de la passe de cohérence sont conservés ; aucun commit ni push n'a été effectué par cette passe.

## 3. Vérifications exécutées

- `pdftotext` sur le PDF régénéré : 0 occurrence de « Redis optionnel », « non indispensable », « 3 mappers » ; statuts ADR corrigés présents ; `pdfinfo` : 25 pages, date de création 2026-12-15.
- Vérification des liens Markdown relatifs (hors `.git`, `.archify`, `.specify`, `.opencode`) : 0 lien cassé.
- Vérification XML des 6 SVG et JSON des 4 sources Archify : valides.
- Recherche d'occurrences résiduelles des formulations obsolètes dans la documentation versionnée : seules les mentions historiques/contextuelles (rapports de revue, ADR-004) subsistent.
- Aucune commande Docker de lancement, aucun job Hadoop, aucune requête MongoDB/Redis n'a été exécuté.

## 4. Décisions toujours ouvertes à lire et arbitrer

D-01, D-03 (contrainte professeur), D-04, D-05, D-06, D-07, D-08, D-09, D-10 (paramètres), D-11, D-12, D-13, D-14, D-15 ; D-16 est hors périmètre initial. Voir `docs/10-open-decisions-and-risks.md`.
