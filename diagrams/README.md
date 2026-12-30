# Diagrammes et schémas

**Mis à jour :** 2026-12-30 (Mission 010 : clôture technique D-01 à D-16, pipeline A–D exécuté en Mission 009). Les SVG versionnés sont des **exports de conception datés** (2026-12-15 à 2026-12-25) ; ils n'ont **pas été régénérés** en Mission 010 et ne reflètent donc pas encore les clôtures D-03/D-04/D-06/D-07/D-08/D-09/D-10/D-11/D-13/D-14/D-15 ni l'exécution Mission 009. La documentation Markdown fait foi.

Le projet comporte **six diagrammes** cohérents avec la documentation :

| Diagramme | Type | SVG versionné | Source éditable versionnée | Statut |
|---|---|---|---|---|
| Architecture logique cible | Archify `architecture` | [`architecture.svg`](architecture.svg) | [`sources/architecture.candidate.json`](sources/architecture.candidate.json) | Revalidé Archify le 2026-12-22 ; périmètre 2025, variante C, WordCount Java (export non régénéré depuis) |
| Flux de données du pipeline | Archify `dataflow` | [`dataflow.svg`](dataflow.svg) | [`sources/dataflow.candidate.json`](sources/dataflow.candidate.json) | Revalidé Archify le 2026-12-22 ; 12 fichiers 2025, WordCount Java |
| Traitement Hadoop (architecture candidate) | SVG éditable direct | [`hadoop-processing.svg`](hadoop-processing.svg) | Le SVG lui-même (éditable) | Conception candidate 2025 ; SVG non régénéré depuis la clôture D-03 (Option A Java natif Parquet, 12 maps/2 reduces, exécutée Mission 009) |
| Modèle MongoDB (collections) | Archify `erd` | [`mongodb-collections.svg`](mongodb-collections.svg) | [`sources/mongodb-collections.candidate.json`](sources/mongodb-collections.candidate.json) | Archify validé |
| Séquence cache-aside Redis | Archify `sequence` | [`cache-aside-sequence.svg`](cache-aside-sequence.svg) | [`sources/cache-aside-sequence.candidate.json`](sources/cache-aside-sequence.candidate.json) | Archify validé ; Redis obligatoire en démonstration via Docker |
| Déploiement Docker | SVG éditable direct | [`docker-deployment.svg`](docker-deployment.svg) | Le SVG lui-même (éditable) | Noms `nyc-mobility-*`, WordCount Java ; stack de développement validée le 2026-12-25 (Redis volatile, healthchecks HDFS+YARN) |

## Sources éditables et archivage

- **Décision d'archivage (2026-12-15) :** les sources JSON éditables des quatre diagrammes Archify sont **versionnées** dans [`diagrams/sources/`](sources/), par copie des `candidate.json` locaux produits le 2026-12-15 et mis à jour le 2026-12-22 (périmètre 2025, WordCount Java). Elles constituent la référence de contenu pour une future régénération.
- Les dossiers `.specify/`, `.archify/` et `.opencode/` restent ignorés par Git : les **HTML interactifs, les reçus de validation et les répertoires de sortie Archify** demeurent locaux et ne sont pas archivés dans le dépôt.
- Les SVG versionnés dans `diagrams/` restent les **exports de référence** : ils ne dépendent d'aucun outil pour être lus.
- Les sources JSON versionnées ont été révisées le 2026-12-22 ; le champ `meta.output` de chaque JSON référence encore un chemin `.archify/...` local, sans effet sur le contenu du diagramme. Toute modification ultérieure doit viser `diagrams/sources/*.candidate.json` puis être répercutée dans le SVG correspondant.

### Limite de reproductibilité

La régénération complète des SVG Archify **n'est pas reproductible avec le seul dépôt** : elle exige l'outil Archify (`3.3.5`) et un Chromium headless, absents du `PATH` au 2026-12-15. Le 2026-12-22, `validate` et `export-svg` d'Archify ont été exécutés avec le Chromium headless local pour `architecture` et `dataflow` (SVG régénérés depuis les JSON source). Les SVG `hadoop-processing.svg` et `docker-deployment.svg` restent édités directement. Les reçus Archify restent locaux dans `.archify/`, ignoré par Git.

## Aperçus

### Architecture

![Architecture logique cible](architecture.svg)

### Flux de données

![Flux de données du pipeline](dataflow.svg)

### Traitement Hadoop (candidat)

![Traitement Hadoop candidat](hadoop-processing.svg)

### Modèle MongoDB

![Modèle documentaire MongoDB](mongodb-collections.svg)

### Séquence cache-aside

![Séquence cache-aside Redis](cache-aside-sequence.svg)

### Déploiement Docker (envisagé)

![Déploiement Docker envisagé](docker-deployment.svg)

## Synchronisation sources / exports

- Pour les diagrammes Archify, toute modification de `diagrams/sources/*.candidate.json` doit être répercutée dans le SVG correspondant (ou régénérée via Archify), puis vérifiée par une revue croisée avec les documents.
- Pour `hadoop-processing.svg` et `docker-deployment.svg`, le SVG est directement la source éditable (pas de conversion intermédiaire) ; il est autonome et lisible dans un navigateur.
- La synchronisation de contenu entre diagrammes et documents est vérifiée par revue croisée (voir `docs/reviews/documentation-consistency-pass-2026-12-15.md`).

### Règle de mise à jour des diagrammes

Les diagrammes sont des **vues dérivées** de la conception, pas des sources de décision :

1. Une décision ouverte ne doit pas être tranchée dans un diagramme : le libellé doit rester explicitement `TBD` / `ouverte` tant que le registre `docs/10-open-decisions-and-risks.md` ne l'a pas actée.
2. Lorsqu'une décision passe en « Décidé » (ou qu'une incohérence documentaire est corrigée), mettre à jour dans le même changement : le registre, les documents/contrats concernés, `diagrams/sources/*.candidate.json`, puis le SVG correspondant.
3. Comme la régénération Archify n'est pas reproductible depuis le seul dépôt, l'édition directe du SVG est autorisée à condition qu'elle reste strictement synchronisée avec le JSON source et que le texte visible du SVG soit vérifié par script.
4. Un diagramme n'est déclaré « validé » qu'après cette vérification croisée document/diagramme.

### Matrice de traçabilité décision → diagrammes

| Décision | Diagramme(s) impacté(s) | Élément à mettre à jour quand la décision sera prise |
|---|---|---|
| D-01 période (**tranchée : 2025 uniquement**, 2022–2024 différé) | `dataflow`, `architecture`, `hadoop-processing` | **Fait le 2026-12-22** : 12 fichiers 2025, 48,7 M lignes, variante C |
| D-03 structure Hadoop (**tranchée : Option A Java MapReduce natif Parquet, Job A/B, 12 maps / 2 reduces, exécutée Mission 009**) | `architecture`, `dataflow`, `hadoop-processing` | **Décision close (Mission 010)** ; SVG non régénérés à ce jour |
| D-04 dimensionnement HDFS | `docker-deployment` | Volumes, réplication, taille de bloc |
| D-05 règles de qualité / seuils | `dataflow`, `hadoop-processing` | Quarantaine, flags, mention des règles |
| D-06 fuseau / DST | `mongodb-collections`, `dataflow` | Représentation temporelle |
| D-07 grains et médiane | `hadoop-processing`, `mongodb-collections` | Grain OD, médiane `null` ou job séparé |
| D-08 index / modèle MongoDB | `mongodb-collections` | Champs, index, clés |
| D-09 API / dashboard | `architecture`, `dataflow`, `docker-deployment`, `cache-aside-sequence` | Framework, service API, requêtes |
| D-10 TTL / invalidation / tag Redis / `run_id` | `cache-aside-sequence`, `architecture`, `docker-deployment` | Clé, TTL, namespace, tag d'image |
| D-11 modèle de prévision | `architecture`, `dataflow`, `mongodb-collections` | Baseline/modèle, champs forecast |
| D-13 format d'échange | `hadoop-processing`, `dataflow` | JSONL / TSV / hybride |
| D-14 `trip_id` / doublons | `dataflow`, éventuellement `mongodb-collections` | Champs canoniques |
| D-15 sécurité / exposition | `docker-deployment`, `architecture` | Ports, auth |
| D-16 extension 2026 / 2022–2024 différé | `dataflow`, `architecture` | Mention « hors périmètre / différé » |

Décisions sans impact graphique direct (à documenter dans les contrats/texte uniquement) : D-02 (choix acté, le détail est déjà dans `docker-deployment`), D-12 (comparaison de période), seuils numériques précis de D-05.

**Dérive corrigée le 2026-12-15 :** le diagramme de séquence affichait `GET /analytics/demand?zone=161&from=…&to=…` alors que le contrat utilise `zone_id` et `granularity=hour`. Le libellé est désormais `GET /analytics/demand?zone_id=161&granularity=hour&…` dans le SVG et dans `sources/cache-aside-sequence.candidate.json`.

## Vérification et limites

- Les quatre artefacts Archify initiaux ont franchi les portes automatisées `finalize` d'Archify (`validate`, `deliver`, `check`, `browser-check` Chromium headless) le 2026-12-15 ; reçus locaux dans chaque dossier `.archify/`. Ces reçus ne sont pas versionnés.
- **Aucune revue visuelle perceptuelle** n'a été demandée ni réalisée (`visualReview: "not-requested"`). Recommandations automatisées initiales conservées pour mémoire :
  - `dataflow` : relation `quality → exchange` routée avec 4 coudes (aucune traversée de nœud) ; après remplacement du libellé « jobs selon analyse », la mise en page est inchangée.
  - `erd` : 4 relations avec détours mesurés sans traversée de nœud (`performance_run`, `forecast_run`, `performance_zone`, `forecast_zone`).
- Les libellés sont en français ; le catalogue de traduction Archify `fr` couvre 513/542 clés du Viewer (29 libellés internes restent en anglais).
- Les diagrammes décrivent la **conception** (exports datés 2026-12-15 à 2026-12-25, non régénérés depuis) : **toutes les décisions D-01 à D-16 sont closes définitivement (Mission 010, 2026-12-30)** et le pipeline A–D a été implémenté et exécuté en Mission 009 (48 722 602 lus, 48 720 153 valides, Job A/B 12 maps / 2 reduces, publication MongoDB idempotente) ; l'API FastAPI, le cache Redis applicatif, la prévision et le dashboard restent à implémenter. Les SVG ne sont donc pas une source d'état d'avancement : voir `docs/README.md` et `docs/reviews/mission010-global-audit-report.md`.
- Le diagramme Hadoop ne reproduit pas l'ancien modèle « 3 mappers » : il présente l'architecture candidate issue de l'analyse (jobs demand/performance et OD, option composite, incertitudes D-03/D-13 à la date de l'export) et le **job pilote WordCount Java** séparé (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`, validé et exécuté sur YARN/HDFS en Mission 004).
- Le diagramme Docker reflète la **stack de développement validée le 2026-12-25** (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` via `redis:8.8` volatile, volumes en place, healthchecks HDFS+YARN/MongoDB/Redis, persistance HDFS-MongoDB vérifiée) ; les étapes ultérieures (chargement 2025, WordCount Java, pipeline A–D Mission 009) sont réalisées mais non reflétées dans le SVG ; restent les composants prévus (API `nyc-mobility-api:dev`/dashboard D-09, cache applicatif).

## Régénération Archify (pour mémoire)

Archify n'était pas sur le `PATH` lors de la finalisation ; les commandes ci-dessous documentent la procédure utilisée initialement. Ne pas prétendre les avoir relancées lors de cette passe.

```bash
ARCHIFY_CHROME=/chemin/vers/chromium \
node <chemin-vers-archify>/bin/archify.mjs finalize <type> \
  diagrams/sources/<nom>.candidate.json .archify/<dossier>/<nom>.html \
  --quality <showcase|standard> --json
```

Puis export SVG :

```bash
node <chemin-vers-archify>/bin/export-svg.mjs \
  .archify/<dossier>/<nom>.html diagrams/<nom>.svg light
```
