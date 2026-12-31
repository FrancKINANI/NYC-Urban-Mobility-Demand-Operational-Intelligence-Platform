# Diagrammes et schémas

**Mis à jour : 2026-12-31 (Missions 009–014)** — **les six diagrammes sont à jour** de l'état réel : décisions D-01 à D-16 closes, pipeline A–D exécuté en Mission 009 (48 722 602 lus, 48 720 153 valides, Job A/B Java MapReduce natif Parquet 12 maps / 2 reduces, MongoDB `nyc_mobility` publié), API FastAPI 8 endpoints, dashboard React/TypeScript/Recharts 5 vues, cache applicatif Redis TTL 300 s et prévision 24 h D-11 implémentés et vérifiés en Missions 011–014 (`seasonal_blend_v1`, 6 288 documents `forecast_hourly_zone`). La migration **Kiri** (URL publique de démonstration, `docs/17-migration-kiri-demonstration-publique.md`) est **à venir** et n'apparaît que comme évolution prévue.

| Diagramme | Type | SVG versionné | Source éditable versionnée | Statut 2026-12-31 |
|---|---|---|---|---|
| Architecture logique | Archify `architecture` | [`architecture.svg`](architecture.svg) | [`sources/architecture.candidate.json`](sources/architecture.candidate.json) | **Régénéré** ; Archify PASS ; pipeline A–F et services implémentés, migration Kiri à venir |
| Flux de données du pipeline | Archify `dataflow` | [`dataflow.svg`](dataflow.svg) | [`sources/dataflow.candidate.json`](sources/dataflow.candidate.json) | **Régénéré** ; Archify PASS ; lecture directe Parquet, MongoDB publié, prévision 24 h, Kiri à venir |
| Traitement Hadoop | SVG éditable direct | [`hadoop-processing.svg`](hadoop-processing.svg) | Le SVG lui-même (éditable) | **Mis à jour** : Job A/Job B Java natifs Parquet, validation/réconciliation, publication MongoDB, WordCount pilote ; aval applicatif implémenté (M011–M014) |
| Modèle MongoDB (collections) | Archify `erd` | [`mongodb-collections.svg`](mongodb-collections.svg) | [`sources/mongodb-collections.candidate.json`](sources/mongodb-collections.candidate.json) | **Régénéré** ; Archify PASS (`standard`) ; 6 collections dont `forecast_hourly_zone` (6 288 docs, 3 index) |
| Séquence cache-aside Redis | Archify `sequence` | [`cache-aside-sequence.svg`](cache-aside-sequence.svg) | [`sources/cache-aside-sequence.candidate.json`](sources/cache-aside-sequence.candidate.json) | **Régénéré** ; Archify PASS ; API FastAPI (D-09), TTL 300 s (D-10), cache vérifié et benchmarké (M012–M014) |
| Déploiement Docker | SVG éditable direct | [`docker-deployment.svg`](docker-deployment.svg) | Le SVG lui-même (éditable) | **Mis à jour** : stack de développement validée + Lab B permanent (master + 2 workers, healthy) + services applicatifs en place ; migration Kiri à venir |

## Sources éditables et archivage

- **Sources JSON versionnées** : `diagrams/sources/*.candidate.json` pour les quatre diagrammes Archify. Le champ `meta.output` pointe vers `.archify/refresh-20261231/<nom>.html` (sorties locales ignorées par Git).
- Les dossiers `.archify/`, `.specify/` et `.opencode/` restent ignorés : les HTML interactifs, reçus de validation et sorties Archify ne sont pas versionnés.
- Les SVG dans `diagrams/` sont les **exports de référence autonomes**, lisibles sans outil.

## Régénération Archify (reproductibilité)

La régénération complète exige l'outil **Archify `3.3.5`** (package du skill local) et un Chromium/Chrome headless. Le 2026-12-31, les quatre diagrammes ont été régénérés avec le Chromium headless local (`chromium_headless_shell-1194`, version 141) :

```bash
export ARCHIFY_CHROME="$HOME/.cache/ms-playwright/chromium_headless_shell-1194/chrome-linux/headless_shell"
ARCH=/chemin/vers/archify/bin/archify.mjs
EXP=/chemin/vers/archify/bin/export-svg.mjs

# Validation + browser-check + HTML (sortie locale ignorée)
node "$ARCH" finalize architecture diagrams/sources/architecture.candidate.json \
  .archify/refresh-20261231/architecture.html --quality showcase --json
# quality standard pour l'ERD MongoDB ; idem dataflow et sequence

# Export SVG (supprimer la cible existante : export-svg refuse d'écraser)
rm -f diagrams/architecture.svg
node "$EXP" .archify/refresh-20261231/architecture.html diagrams/architecture.svg light
```

**Résultats observés le 2026-12-31** : `validate`, `deliver`, `check` et `browser-check` **PASS** pour `architecture`, `dataflow`, `mongodb-collections` (`--quality standard`) et `cache-aside-sequence`. Seul diagnostic résiduel : complétude de traduction (`fr`, 29 libellés internes restent en anglais), sans échec de porte. **Aucune revue visuelle perceptuelle** n'a été réalisée ; les vérifications sont automatisées (receipts Archify + inspection croisée texte SVG/JSON).

Les deux SVG directs (`hadoop-processing.svg`, `docker-deployment.svg`) sont édités directement et validés comme XML bien formé ; ils ne dépendent d'aucun outil de rendu.

## Aperçus

### Architecture

![Architecture logique](architecture.svg)

### Flux de données

![Flux de données du pipeline](dataflow.svg)

### Traitement Hadoop

![Traitement Hadoop Java MapReduce natif Parquet](hadoop-processing.svg)

### Modèle MongoDB

![Modèle documentaire MongoDB](mongodb-collections.svg)

### Séquence cache-aside

![Séquence cache-aside Redis](cache-aside-sequence.svg)

### Déploiement Docker

![Déploiement Docker — développement et Lab B](docker-deployment.svg)

## Synchronisation sources / exports

- Toute modification de `diagrams/sources/*.candidate.json` doit être répercutée dans le SVG correspondant via Archify (procédure ci-dessus), puis vérifiée par revue croisée documentaire.
- Pour `hadoop-processing.svg` et `docker-deployment.svg`, le SVG est directement la source éditable ; toute mise à jour de l'état du pipeline/infrastructure doit être répercutée dans le même changement.
- Les diagrammes sont des **vues dérivées** de la conception et de l'état vérifié, pas des sources de décision : les décisions font foi dans `docs/10-open-decisions-and-risks.md` et les ADR.

### Matrice de traçabilité décision → diagrammes

| Décision | Diagramme(s) impacté(s) | État au 2026-12-31 |
|---|---|---|
| D-01 période 2025 uniquement | `dataflow`, `architecture`, `hadoop-processing` | Fait : 12 fichiers, 48,7 M lignes, variante C |
| D-03/D-13 Java MapReduce natif Parquet (Option A), Job A/B, 12 maps/2 reduces | `architecture`, `dataflow`, `hadoop-processing` | **Fait** : Java natif Parquet, lecture directe `clean/`, sans conversion texte |
| D-04 dimensionnement HDFS / RF | `docker-deployment` | Fait : stack dev mono-nœud RF=1 ; Lab B 2 DNs RF=2 logique, profil A 128 MiB / profil B 1 MiB par surcharge |
| D-05/D-06/D-14 règles qualité, fuseau, provenance | `dataflow`, `hadoop-processing` | Fait : rejet minimal + flags, `America/New_York` fall-back fusionné, provenance source ; mentions dans les cartes |
| D-07 grains et médiane nulle | `hadoop-processing`, `mongodb-collections` | Fait : `median_duration_min=null`, OD grain jour |
| D-08 index / modèle MongoDB | `mongodb-collections` | Fait : index créés, 8 `explain` IXSCAN (M009) ; revalidés API (M011) et forecast (M014) |
| D-09 API FastAPI + React/TypeScript/Recharts | `architecture`, `dataflow`, `docker-deployment`, `cache-aside-sequence` | **Implémenté et vérifié (M011–M014)** : 8 endpoints, dashboard 5 vues |
| D-10 TTL 300 s / clé `run_id` actif / fallback / Redis volatile | `cache-aside-sequence`, `architecture`, `docker-deployment` | **Implémenté et benchmarké (M012–M014)** : TTL 300 s, fallback MongoDB, Redis vérifié |
| D-11 prévision 24 h / baselines | `architecture`, `dataflow`, `mongodb-collections` | **Implémenté et vérifié (M014)** : `seasonal_blend_v1`, 6 288 docs, 3 index, API `/forecast`, vue Forecast |
| D-15 sécurité locale (loopback, sans auth) | `docker-deployment`, `architecture` | Fait : ports `127.0.0.1`, aucune exposition publique ; migration Kiri à venir pour la démo |
| D-16 hors périmètre 2022–2024/2026/autres types | `dataflow`, `architecture` | Fait : Yellow Taxi 2025 uniquement |
| D-02 Docker Compose, D-12 variation | déjà dans `docker-deployment` / contrats | D-02 reflété (deux profils Compose) ; D-12 sans impact graphique direct |

## Limites connues des diagrammes

- Les diagrammes décrivent l'**état vérifié au 2026-12-31** : pipeline A–D (M009), API FastAPI, dashboard 5 vues, cache Redis et prévision 24 h (M011–M014) sont implémentés et vérifiés localement. La migration **Kiri** et l'exposition d'une URL publique sont **à venir** et ne sont pas encore opérationnelles.
- Le Lab B est un cluster logique (2 DataNodes/RF=2 sur 2 conteneurs, un seul hôte physique et un disque) : aucune tolérance aux pannes physique ni HA n'est revendiquée.
- Les images Docker gardent des tags mutables (S-08) ; les images Hadoop 3.5.0 reconstruites le 2026-12-30 embarquent `snappy-java 1.1.10.9` (remplacement de 1.1.10.4 dans le jar et le WAR YARN ; scan Trivy 0 vuln `snappy-java`, vulnérabilités résiduelles de l'image de base tracées dans `docs/10` §3 ; snapshot TLC considéré de confiance).
- `hadoop-processing.svg` et `docker-deployment.svg` ne prétendent pas remplacer la documentation de référence (`docs/12`, `docs/15`, `docs/14`, `docs/17`) pour les procédures d'exploitation.
