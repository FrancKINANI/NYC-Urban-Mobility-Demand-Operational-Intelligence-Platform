# Mission 010-C — Final Documentation Reconciliation & Closure

**Date :** 2026-12-30
**Statut :** **terminée, commitée et poussée** — corrections documentaires appliquées, rapport Mission 010 consolidé, risque runtime Hadoop tracé, décision Taxi Zone Lookup documentée, PDF v1.8 régénéré, vérifications finales exécutées. Livrée dans le commit `e941284748b01fbd5d2ab70cada3c7f6b376f664` (`Complete Mission 010-C: documentation reconciliation, CI status, Hadoop runtime risk and lookup decision`, 15 fichiers), poussé sur `origin/main` ; CI `completed/success` (run `52778791193`).
**Dépôt :** `FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform`, branche `main`, livraison Mission 010-C dans le commit `e941284748b01fbd5d2ab70cada3c7f6b376f664` (poussé sur `origin/main`), CI de référence run `52778791193` (`completed/success`, jobs `Repository checks` et `Build Java jobs and PoCs`) ; run précédent `52776410451` sur `539687a` également `success`. Une correction d'en-tête de ce rapport a été poussée dans le commit immédiatement suivant.
**Périmètre :** documentation uniquement (plus le PDF régénéré) ; aucun changement de code Python/Java, de POM, de contrat, de règles qualité, de données HDFS/MongoDB ou de conteneurs. Mission 011 **non commencée**.
**Rapport consolidé associé :** [`mission010-global-audit-report.md`](mission010-global-audit-report.md).

---

## A. Résumé exécutif

La Mission 010-C réconcilie la documentation avec l'état réel vérifié du dépôt avant tout démarrage de la Mission 011 :

1. **Terminologie qualité (Mission A)** : la confusion « distances nulles / durées nulles » est levée dans les documents actifs. Le profil 2025 mesure `trip_distance_mi IS NULL = 0`, `trip_distance_mi == 0 = 1 402 958` (2,8795 %), `trip_distance_mi < 0 = 0` ; le run Mission 009 rejette les lignes invalides et flague `ZERO_DISTANCE = 1 402 945` lignes valides, tandis que `NULL_VALUE = 11 610 722` couvre les valeurs nulles d'autres champs. `src/quality/policy.py` distingue déjà zéro et `NULL` ; aucun changement de code n'était nécessaire.
2. **Rapport Mission 010 (Mission B)** : `docs/reviews/mission010-global-audit-report.md` est consolidé avec un **état final unique** (87 tests Python, 37 tests JUnit, 5 intégrations HDFS opt-in, commits `539687a`, CI `success`, PDF v1.8, diagrammes 6/6, `snappy-java 1.1.10.9` / `aircompressor 2.0.3` dans les poms) et une **annexe historique clairement séparée** pour les constats périmés (80 tests, scans absents, etc.).
3. **Statuts CI (Mission C)** : tous les documents actifs indiquent le run `52776410451` sur `539687acd3032c4b0d58450d24d65a47ea8b9ede` (`completed/success`, event `push`, jobs `Repository checks` et `Build Java jobs and PoCs`). Ils précisent explicitement que la CI **n'exécute ni les 5 tests d'intégration HDFS opt-in ni les scans CVE** (`pip-audit`/Trivy).
4. **Risque runtime Hadoop (Mission D)** : le risque `snappy-java 1.1.10.4` embarqué dans les deux images runtime non reconstruites est tracé dans `docs/10-open-decisions-and-risks.md` §3 avec digests, chemins de jars, classification, impact et action future. La stack n'est **pas** déclarée exempte de vulnérabilités.
5. **Taxi Zone Lookup (Mission E)** : le fichier `data/reference/taxi_zone_lookup.csv` est **déjà suivi par Git** (ajouté dans `0a9b122`). Décision : conserver ce snapshot versionné, sans téléchargement automatique, avec provenance TLC, `Last-Modified 2024-02-22`, taille, 265 zones, SHA-256 et **absence de licence explicite** documentés ; le pipeline échoue proprement s'il est absent.
6. **Cohérence finale (Mission F)** : `README.md`, `tests/README.md`, `docs/README.md`, `reports/README.md`, `docs/10`, `docs/12`, `docs/03`, `docs/04`, `docs/14`, `docs/cahier-des-charges.md` + PDF v1.8 (28 pages) sont alignés ; liens et références vérifiés ; aucun futur (API, dashboard, cache applicatif, prévision) n'est présenté comme opérationnel.

**Vérification finale :** `87 passed, 5 skipped` (`.venv/bin/python -m pytest -q`, 0,92 s), `check_readme_links.py` OK, `compileall` OK, `git diff --check` OK, PDF régénéré vérifié (`pdfinfo`/`pdftotext`, 28 pages A4). **Commit `e941284` poussé ; CI `success` (run `52778791193`).**

---

## B. Anomalies constatées et résolution

| ID | Anomalie vérifiée avant correction | Emplacement | Résolution | Statut |
|---|---|---|---|---|
| A-1 | Formulations « distances nulles / durées nulles » ambiguës pouvant laisser croire à des `NULL` | `docs/03:191`, `docs/04:81/98`, `docs/10` D-05/risque/journal, `docs/14:780`, `docs/cahier-des-charges.md:168` | Remplacées par « égales à 0 », avec `IS NULL = 0`, `== 0 = 1 402 958` (2,8795 %), 0 négative, `ZERO_DISTANCE = 1 402 945` sur lignes valides, distinction `ZERO_*` vs `NULL_VALUE` | **Corrigé** |
| A-2 | Occurrences génériques « nulles » dans fixtures/critères | `docs/09:32`, `docs/14:854`, `docs/cahier-des-charges.md:396/491` | Volontairement conservées (cas limites de tests, formulation générique acceptable) ; journal historique `docs/10:70` conservé tel quel | **Conforme** |
| B-1 | Rapport Mission 010 contradictoire : 80 tests, PDF v1.5, scans absents, aucun commit, lookup non suivi, addendum H présenté comme correctif d'un état final | `docs/reviews/mission010-global-audit-report.md` | Réécrit : état final unique A–G + annexe historique séparée ; versions `aircompressor 2.0.3`, 87 tests, 37 JUnit, 5 intégrations HDFS, CI `52776410451`, commit `539687a` | **Corrigé** |
| C-1 | Statut CI obsolète (`0a9b122`, compléments « non poussés ») | `README.md:327`, `tests/README.md:74`, `docs/README.md`, `reports/README.md`, `docs/10` journal | Mis à jour sur `539687a` / run `52776410451` `success` ; périmètre CI explicite (HDFS opt-in et CVE hors CI) | **Corrigé** |
| C-2 | Mentions « PDF régénéré depuis le Markdown v1.7 » et « PDF reste en v1.5 » | `docs/10:101`, `docs/12:248` | Remplacées par Markdown v1.8 / PDF v1.8 28 pages ; `docs/README.md` aligné | **Corrigé** |
| D-1 | Risque runtime `snappy-java 1.1.10.4` mentionné sans traçabilité complète ni action future | `docs/10` registre des risques | Ligne de risque dédiée : images/digests, jars, classification, impact, action future (reconstruction contrôlée, non-régression, scan image) ; ligne CI incomplète ajoutée | **Corrigé** |
| E-1 | Lookup décrit comme « non suivi » dans `data/README.md` alors qu'il est suivi depuis `0a9b122` ; licence non documentée | `data/README.md`, `docs/03`, `docs/cahier-des-charges.md` §5.1 | Section provenance/licence/intégrité ajoutée ; décision de snapshot versionné documentée ; mention « données brutes jamais versionnées » nuancée par l'exception lookup | **Corrigé** |
| F-1 | Index incomplets (rapport 010-C absent, références 27 pages) | `docs/README.md`, `docs/reviews/README.md`, `reports/README.md` | Index mis à jour ; PDF porté à 28 pages (~1,18 Mo) | **Corrigé** |
| F-2 | Espaces de fin signalés par `git diff --check` dans `docs/10` | `docs/10:3`, `docs/10:46` | Supprimés ; `git diff --check` rc=0 | **Corrigé** |
| F-3 | `docs/README.md` journal citait encore `aircompressor 0.27` | `docs/README.md:85` | Corrigé en `aircompressor 2.0.3` (version réelle des poms) | **Corrigé** |
| F-4 | `docs/12` annonçait 27 pages pour le PDF | `docs/12:248` | Corrigé en 28 pages A4 (~1,18 Mo) après régénération | **Corrigé** |

---

## C. Corrections fichier par fichier

| Fichier | Modification appliquée |
|---|---|
| `data/README.md` | Exception « Parquet bruts non versionnés » nuancée (snapshot lookup versionné) ; nouvelle section « Taxi Zone Lookup — provenance, licence et snapshot reproductible » (source TLC, URL, `Last-Modified 2024-02-22`, 12 331 octets, 266 lignes physiques = 1 en-tête + 265 zones, SHA-256 `1a99e105092230f8620f301edcca7f80d3080642ff404d28ed957d3fa222c8ed`, licence explicite absente, contrôles `ingest_hdfs.py`/`validate_lookup_csv`) |
| `docs/03-data-feasibility-report.md` | §4 lookup : intégrité du snapshot suivi et licence non déclarée ; conclusion : distinction durées/distances égales à 0, `NULL`, négatives, extrêmes, renvoi D-05/`policy.py` |
| `docs/04-data-plan-and-contracts.md` | Mesures 2025 : durées/distances **égales à 0**, `0` `NULL`, `0` négative, `1 402 945` valides flaggées `ZERO_DISTANCE` ; ligne `ZERO_DURATION`/`ZERO_DISTANCE` : zéro strict jamais `NULL`, négatif rejeté `NEGATIVE_DISTANCE`, `NULL` via `NULL_VALUE` |
| `docs/10-open-decisions-and-risks.md` | En-tête daté Mission 010-C ; D-05 et journal profilage précisés ; ligne risque qualité précisée ; **nouvelle ligne risque runtime Hadoop** (images/digests/jars, classe, action future) ; **nouvelle ligne risque CI incomplète** ; correction `aircompressor 0.27` → `2.0.3` ; journal 010-C ajouté ; recommandations mises à jour |
| `docs/14-analytical-pipeline-architecture.md` | Ligne risque anomalies : durées/distances égales à 0 (`0` `NULL`, `0` négative), distinction zéro/`NULL` |
| `docs/cahier-des-charges.md` | Ligne Version v1.8 complétée (010-C, zéro ≠ `NULL`, snapshot lookup, risque runtime) ; §5.1 : exception Parquet bruts / snapshot lookup versionné avec SHA-256 et licence non déclarée |
| `docs/cahier-des-charges.pdf` | Régénéré depuis le Markdown v1.8 mis à jour (Chromium headless ; 28 pages A4, ~1,18 Mo, date 2026-12-30 15:14 UTC ; vérifié `pdfinfo`/`pdftotext`) |
| `README.md` | Paragraphe validation : périmètre CI exact (run `52776410451` sur `539687a`, jobs, `87 passed, 5 skipped`), HDFS opt-in et scans CVE explicitement hors CI |
| `tests/README.md` | §5 CI : 87 tests, pas de HDFS opt-in ni de scans CVE, dernier run `success` sur `539687a` |
| `docs/README.md` | Tableau des documents et index académique alignés (010-C, 87 tests, CI, risque runtime) ; PDF 28 pages ; `aircompressor 2.0.3` ; journal 010-C ajouté |
| `docs/reviews/README.md` | Ligne Mission 010 actualisée (rapport consolidé) ; **nouvelle ligne Mission 010-C** vers ce rapport |
| `reports/README.md` | Section Mission 010 actualisée : rapport consolidé + rapport 010-C + statut CI/frontière HDFS/CVE |
| `docs/reviews/mission010-global-audit-report.md` | Réécrit en état final unique A–G + annexe historique séparée ; versions, tests, CI, lookup, sécurité (`snappy-java 1.1.10.4` ouvert), PDF v1.8 28 pages |
| `docs/reviews/mission010c-final-closure-report.md` | **Créé** (présent rapport, sections A–I) |

Aucun fichier de code (`src/`, `jobs/`, `poc/`, `scripts/`), de test, de configuration Docker/CI, de POM ou de preuve historique (`reports/evidence/mission009_*`, rapports antérieurs) n'a été modifié.

---

## D. Décisions

### D.1 Terminologie qualité (`NULL` vs zéro)

- `trip_distance_mi IS NULL = 0` dans le profil 2025 ; `trip_distance_mi == 0 = 1 402 958` (2,8795 %) ; `trip_distance_mi < 0 = 0`.
- Seuils extrêmes mesurés : 2 870 distances > 100 mi, 14 916 durées > 6 h, 12 242 vitesses > 100 mph, 27 846 lignes concernées par au moins un seuil.
- Run Mission 009 : `ZERO_DISTANCE = 1 402 945` sur lignes valides (écart de 13 avec le brut lié aux lignes rejetées) ; `NULL_VALUE = 11 610 722` (valeurs nulles d'autres champs, jamais assimilées à zéro).
- Décision : **aucun changement de règle ni de code** ; `src/quality/policy.py` et `tests/unit/test_quality_production_policy.py` portent déjà la distinction (`ZERO_DISTANCE` exige `is_valid(distance) & distance == 0`, `NULL_VALUE`, `NEGATIVE_DISTANCE` et vitesse calculée si distance > 0 et durée > 0). La documentation est alignée sur le code et les preuves.

### D.2 Décisions de gouvernance confirmées

- **D-01 à D-16 closes définitivement** ; D-03/D-13 sur critères techniques ; T008 close ; ADR-002 volontairement `Proposed` ; mentions factuelles Redis « exigence du professeur » conservées (D-10).
- Aucune décision nouvelle n'invalide le périmètre Yellow Taxi 2025 ni les résultats Mission 009.

### D.3 Taxi Zone Lookup — décision et option reproductible retenue

| Élément | Valeur vérifiée |
|---|---|
| Statut Git | **Déjà suivi** depuis le commit `0a9b122` (blob `5ac794c…`) ; `.gitignore` exclut `data/` puis réautorise `!data/reference/taxi_zone_lookup.csv` |
| Source | NYC Taxi & Limousine Commission, page officielle *TLC Trip Record Data* (`https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page`) ; URL du fichier `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv` |
| Version / intégrité | `Last-Modified: Thu, 22 Feb 2024 21:33:00 GMT`, HTTP 200, `Content-Length: 12 331` ; snapshot 12 331 octets, 266 lignes physiques (en-tête + 265 zones), colonnes `LocationID,Borough,Zone,service_zone`, IDs 1..265 contigus ; SHA-256 `1a99e105092230f8620f301edcca7f80d3080642ff404d28ed957d3fa222c8ed` |
| Licence | **Aucune licence explicite SPDX/CC** dans le CSV ni sur la page TLC ; champ `license` vide dans la métadonnée Socrata consultée. Décision : ne pas inventer de licence ; documenter attribution NYC TLC, usage académique/local, vérification avant toute redistribution |
| Option retenue | **Snapshot immuable versionné par Git**, sans téléchargement automatique au démarrage ; toute mise à jour = nouveau snapshot documenté (URL, date, SHA-256, contrôle 265 lignes) |
| Garanties pipeline | `src/ingestion/ingest_hdfs.py` échoue explicitement (`IngestionError`) si le fichier est absent ; `validate_lookup_csv()` vérifie colonnes, 265 lignes et IDs 1..265 ; manifeste d'ingestion avec taille et SHA-256 |
| Alternative écartée | Téléchargement automatique à l'ingestion : non retenu (dépendance réseau, source non figée, licence non explicite, reproductibilité moindre) |

### D.4 Périmètre CI et gestion du risque runtime

- La CI reste **telle quelle** (pas de modification du workflow) : elle vérifie `pytest` (87), `pip check`, `compileall`, `bash -n`, liens README, compose et Maven `verify` (37 JUnit) ; **elle ne lance pas** les 5 intégrations HDFS opt-in ni les scans CVE. Ce périmètre est documenté sans le surévaluer ; son extension est recommandée en Mission 011.
- Le risque runtime `snappy-java 1.1.10.4` n'est **pas corrigé** dans cette mission (pas de reconstruction d'image sans autorisation) ; il est classé, tracé et associé à une action future.

### D.5 Git

- Mission 010-C commitée et poussée dans `e941284748b01fbd5d2ab70cada3c7f6b376f664` sur `origin/main` (15 fichiers, +397/−216), CI `completed/success` (run `52778791193`).

---

## E. Sécurité

### E.1 Risque runtime `snappy-java 1.1.10.4` (classé, ouvert)

| Élément | Détail vérifié |
|---|---|
| Images concernées | `nyc-mobility-hadoop:3.5.0` (ID `sha256:8622e2a78cbcfe0626fdbba4e3321caca7ed6b11d27c8d947c3a99a9b3506765`, créée `2026-12-24T22:42:28.077Z`) et `nyc-mobility-hadoop-lab:3.5.0` (ID `sha256:b936221baffb21d9f897f7378c7e180048340b2fa05fd330d45697aa77f2af1f`, créée `2026-12-29T17:22:55.754Z`) |
| Jars embarqués | `/opt/hadoop/share/hadoop/common/lib/snappy-java-1.1.10.4.jar` et `/opt/hadoop/share/hadoop/hdfs/lib/snappy-java-1.1.10.4.jar` |
| Écart avec le code analytique | Poms et jars shaded reconstruits utilisent `snappy-java 1.1.10.9` et `aircompressor 2.0.3` (CVE commentées : CVE-2025-67721, CVE-2026-93451/93452/108106/116590) et ont été scannés sans vulnérabilité HIGH/CRITICAL/MEDIUM ; ces versions **ne sont pas** dans les images runtime |
| Classification | **Ouvert** — risque **Moyen en local** (D-15 : services en loopback uniquement, pas d'exposition réseau) / **Élevé hors contexte local ou avec données non fiables** (désérialisation/compression côté Hadoop si vulnérabilité exploitée) |
| Impact | Vulnérabilité potentielle de la dépendance de compression runtime des conteneurs Hadoop/MR ; la stack n'est **pas** déclarée exempte de vulnérabilités |
| Action future | 1) reconstruire les images Hadoop avec une version corrigée de `snappy-java` (≥ 1.1.10.9) ou une image de base mise à jour ; 2) exécuter `mvn verify` et une non-régression Hadoop/Parquet (fixtures + échantillon borné) ; 3) scanner la nouvelle image avec Trivy avant tout déploiement ; ne pas reconstruire sans autorisation ni validation |
| Suivi | `docs/10-open-decisions-and-risks.md` §3 (ligne dédiée) et §4 recommandation 4 ; `docs/reviews/mission010-global-audit-report.md` §C |

### E.2 Autres points de sécurité

- **Scans CVE** : résultats documentés (`pip-audit` 0 vulnérabilité ; Trivy poms/jars 0 HIGH/CRITICAL/MEDIUM ; secrets 0 ; misconfig LOW uniquement). `trivy` n'est pas installé sur l'hôte à la clôture ; les sorties brutes ne sont pas versionnées. La CI ne les exécute pas.
- **Lookup** : fichier public de référentiel géographique (boroughs/zones), sans secret ni donnée personnelle ; licence non explicite documentée.
- **Secrets** : aucun secret ajouté ; `.env*` ignoré ; les manifestes Mission 009 n'ont pas été modifiés.
- **Docker/HDFS/MongoDB** : aucune opération destructive, aucun volume touché, conteneurs non redémarrés, image non reconstruite.

---

## F. Tests et vérifications

Aucun code Python/Java, POM ou règle qualité n'a été modifié : les tests proportionnés sont documentaires et de non-régression légère. Aucun test d'intégration HDFS ni `mvn verify` n'a été relancé (inutile sans changement HDFS/Java/POM) ; les dernières preuves CI (`52776410451`) et locales restent la référence.

| Vérification | Commande | Résultat |
|---|---|---|
| Tests unitaires Python | `.venv/bin/python -m pytest -q` | **87 passed, 5 skipped** (intégration HDFS désactivée sans `NYC_RUN_INTEGRATION=1`) en 0,92 s |
| Liens locaux README | `.venv/bin/python .github/scripts/check_readme_links.py` | `All local README links point to existing paths.` |
| Syntaxe Python | `.venv/bin/python -m compileall -q scripts src poc` | rc=0 |
| Liens Markdown des documents modifiés | contrôle relatif Python sur `README.md`, `docs/03`, `docs/04`, `docs/10`, `docs/12`, `docs/14`, `docs/cahier-des-charges.md`, `docs/README.md`, `docs/reviews/*.md`, `reports/README.md`, `tests/README.md`, `data/README.md` | **Tous les liens locaux résolus** (fichiers cibles existants) |
| Diff | `git diff --check` | rc=0 |
| PDF | `pdfinfo` / `pdftotext docs/cahier-des-charges.pdf` | Titre « Cahier des charges v1.8 », **28 pages A4**, ~1,18 Mo, contient « 1 402 958 distances égales à 0 », snapshot Taxi Zone Lookup, clôture 010-C |
| Références croisées | recherche des marqueurs obsolètes (`80 tests`, `v1.5`, `v1.7`, `0.27`, `non poussé`, `non suivi`, `27 pages`) dans les documents actifs | Aucune contradiction restante (seules occurrences historiques/annexe explicitement datées) |
| CI de référence | `gh run view 52776410451` | `completed/success`, `push`, SHA `539687acd3032c4b0d58450d24d65a47ea8b9ede`, jobs `Repository checks` et `Build Java jobs and PoCs` |
| Travail HDFS/MongoDB | aucune commande destructive, aucun rerun des 48,7 M lignes | Conforme (preuves Mission 009 intactes) |

---

## G. État final

### G.1 Dépôt et CI

- **Commit de livraison Mission 010-C :** `e941284748b01fbd5d2ab70cada3c7f6b376f664` sur `main`, poussé sur `origin/main` (`539687a..e941284`) ; correction d'en-tête de ce rapport dans le commit suivant.
- **CI du HEAD :** run `52778791193` `completed/success` — job `Repository checks` (`87 passed, 5 skipped`, `pip check`, `compileall`, `bash -n`, liens README, compose dev/Lab B), job `Build Java jobs and PoCs` (`mvn -B -q verify`, 37 tests JUnit) ; run précédent `52776410451` sur `539687a` `success`.
- **Fichiers Mission 010-C commités dans `e941284` (15) :** `data/README.md`, `docs/03-data-feasibility-report.md`, `docs/04-data-plan-and-contracts.md`, `docs/10-open-decisions-and-risks.md`, `docs/12-docker-environment.md`, `docs/14-analytical-pipeline-architecture.md`, `docs/cahier-des-charges.md`, `docs/cahier-des-charges.pdf`, `README.md`, `tests/README.md`, `docs/README.md`, `docs/reviews/README.md`, `reports/README.md`, `docs/reviews/mission010-global-audit-report.md`, `docs/reviews/mission010c-final-closure-report.md` ; arbre propre après push.

### G.2 Documentation

- **État unique de référence** : `docs/reviews/mission010-global-audit-report.md` (A–G + annexe historique) et présent rapport (A–I).
- **Cahier des charges** : Markdown v1.8 et PDF v1.8 (28 pages) synchronisés le 2026-12-30.
- **Décisions/risques** : `docs/10-open-decisions-and-risks.md` porte D-01..D-16 closes, le risque runtime Hadoop, le risque CI incomplète et le journal 010-C.
- **Lookup** : provenance, licence (non déclarée), intégrité et décision de snapshot dans `data/README.md`, `docs/03`, `docs/cahier-des-charges.md`.
- **Non implémenté, non revendiqué** : API FastAPI, dashboard React/TypeScript/Recharts, cache Redis applicatif, prévision 24 h / `forecast_hourly_zone`, benchmark Redis, tests d'intégration MongoDB/Redis/API, orchestration YARN/WebHDFS, `tests/contract/` complets, `tests/e2e/`.

### G.3 Résultats Mission 009 et données (inchangés)

48 722 602 lignes lues, 48 720 153 valides, 2 449 rejetés, 13 710 295 valides flaggés ; Job A et Job B `SUCCEEDED` (12 maps / 2 reduces) ; 1 430 167 clés heure×zone ; 4 349 888 clés OD ; réconciliation `sum=48 720 153` ; publication MongoDB idempotente (265 zones, 8 `explain` IXSCAN) ; preuves `reports/evidence/mission009_*` intactes ; Lab B mono-hôte (1 master + 2 workers logiques sur un seul hôte physique).

---

## H. Limites et réserves

1. **Image Hadoop runtime non reconstruite** : `snappy-java 1.1.10.4` reste présent dans `nyc-mobility-hadoop:3.5.0` et `nyc-mobility-hadoop-lab:3.5.0` ; risque classé ouvert (Moyen local / Élevé hors contexte local), action future planifiée.
2. **CI incomplète** : le run `52776410451` ne couvre ni les 5 tests d'intégration HDFS opt-in, ni les scans CVE (`pip-audit`/Trivy), ni le scan de l'image runtime. Les scans sont uniquement documentés (sorties non versionnées, `trivy` absent de l'hôte à la clôture).
3. **Tests encore absents** : intégration MongoDB/Redis/API automatisée, orchestration `run_analytics.py` avec faux YARN/WebHDFS, `tests/contract/` complets, `tests/e2e/`, test de charge.
4. **Étapes E/F non commencées** : API FastAPI, dashboard, cache Redis applicatif, prévision 24 h (`forecast_hourly_zone`), règle de variation D-12, benchmark Redis réel, revalidation `explain("executionStats")` sur requêtes API réelles.
5. **Lab B mono-hôte** : performances non extrapolables à un cluster multi-machines ; RF=2 logique.
6. **Hygiène Git** : S-08 (tags mutables/digests) ouvert localement ; Mission 010-C commitée et poussée (`e941284`), arbre propre hors corrections ultérieures (voir rapport de correction runtime).
7. **Documentation** : revue visuelle humaine des SVG non effectuée ; le PDF est un export daté à régénérer après toute modification du Markdown ; les sorties brutes de scans CVE ne sont pas archivées dans Git.

---

## I. Recommandation — verdict Mission 011

**Verdict : GO WITH RESERVATIONS.**

Le socle nécessaire à la Mission 011 est **prêt et vérifié** : MongoDB `nyc_mobility` contient les agrégats validés et indexés (1 430 167 demand/performance, 4 349 888 OD, 265 zones), les contrats et décisions D-01..D-16 sont closes, le code Python est couvert par 87 tests, les modules Java par 37 tests JUnit, la CI est verte sur `539687a`, et la documentation est réconciliée (PDF v1.8, diagrammes 6/6, risque runtime et décision lookup tracés).

**Réserves à lever ou encadrer pendant la Mission 011 :**

1. Démarrer l'API FastAPI **en lecture seule** sur `nyc_mobility` avec les contrats existants ; ne pas modifier les résultats métier Mission 009.
2. Implémenter le cache Redis selon D-10 (TTL 300 s, clé `dataset_version`/`run_id`, fallback MongoDB) et produire le **benchmark réel** ; rejouer `explain("executionStats")` sur les requêtes API effectives.
3. Ajouter les tests d'intégration MongoDB/Redis/API et l'orchestration, puis étendre la CI aux scans CVE et à des étapes contrôlées ; ne pas présenter la CI actuelle comme couvrant HDFS opt-in ou les CVE.
4. Planifier et faire autoriser la **reconstruction contrôlée des images Hadoop** avec `snappy-java` corrigé (≥ 1.1.10.9), non-régression Hadoop/Parquet et nouveau scan Trivy ; d'ici là, maintenir strictement l'exposition loopback (D-15).
5. Ne pas lancer le dashboard et la prévision (D-11/D-12) avant la stabilisation des endpoints API et du contrat de cache.
6. Faire autoriser explicitement le commit (et le push) de la Mission 010-C avant toute nouvelle modification, et vérifier la CI après ce push.
