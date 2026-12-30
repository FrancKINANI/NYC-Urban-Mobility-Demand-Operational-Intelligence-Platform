> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Passe de cohérence documentaire — 2026-12-15

**Objet :** passe ciblée de cohérence après finalisation documentaire, sans nouvelle décision d'architecture et sans code de pipeline.
**Périmètre :** README, `docs/`, ADR, Spec Kit (`spec.md`, `plan.md`, `research.md`, `data-model.md`, `quickstart.md`, `tasks.md`, `analysis.md`, checklist), contrats, diagrammes et registre des décisions.
**Contrainte de contribution :** aucun commit ni push effectué par l'agent lors de cette passe.

## 1. Problèmes identifiés

1. **Redis incohérent entre spécification et architecture.** `spec.md` (FR-013, FR-014, SC-006, US3) traitait Redis comme un élément systématique de la démonstration, tandis que ADR-007, `docs/05-architecture.md`, `docs/06-data-schemas-and-api.md`, le contrat Redis, `research.md`, `plan.md`, `tasks.md` et `docs/12-docker-environment.md` le présentaient comme un cache optionnel « si retenu », avec une image absente et un rôle à confirmer.
2. **Contexte académique non reflété.** Le porteur a confirmé que **Redis est obligatoire, imposé par le professeur**, et que l'infrastructure utilisera **Docker**. Or plusieurs passages envisageaient encore l'omission de Redis (« si retenu », « Redis omis »), voire un bénéfice mesuré comme condition de son maintien, ce qui contredisait l'exigence académique.
3. **D-02 (Docker) encore formulée par endroits comme un choix à faire ou des « détails à valider » ambigus.** Le choix Docker est tranché ; seuls la configuration de déploiement, le dimensionnement et la validation d'exécution restent en attente.
4. **Rapport de finalisation inexact sur l'état Git.** Le rapport `documentation-finalization-2026-12-15.md` affirmait en tête et en section 7 qu'aucun commit ni push n'avait été effectué. C'était vrai au moment de la revue initiale par l'agent, mais le dépôt contient depuis le commit `71912cf` du porteur, aligné sur `origin/main` lors de la présente passe.
5. **Sources Archify non archivées.** Les `candidate.json` des quatre diagrammes Archify étaient uniquement dans `.archify/`, ignoré par Git ; `diagrams/README.md` reconnaissait la limite sans stratégie d'archivage. De plus, la copie source de l'architecture contenait encore « Orchestration exacte des 3 mappers + reducer : D-03 » et « Environnement d'exécution (cluster école ou Docker) : D-02 ».
6. **Numérotation des tâches discontinue.** `tasks.md` passait de **T018** à **T020**, sans T019 ni explication.
7. **Divergences résiduelles.** Occurrences de « Redis optionnel / non indispensable / si retenu », de Redis « éventuellement » dans le flux, de tâches conditionnelles (« si Redis retenu »), de checkpoints conditionnels et d'une recommandation de ne pas faire de Redis un prérequis de l'API.

## 2. Corrections effectuées

### 2.1 Redis — exigence académique vs disponibilité applicative

Distinction désormais explicite dans l'ensemble de la documentation :

- **Obligatoire pour la démonstration** : exigence du professeur ; Redis doit être déployé via Docker, démarré, testé (miss/hit, TTL, invalidation/versionnement, fallback, métriques) et benchmarké avec des résultats réels. L'omission, la simulation d'un hit ou la suppression de Redis ne sont plus présentées comme des options.
- **Non requis pour le cœur applicatif et la disponibilité des données** : MongoDB reste la source de vérité ; le fallback MongoDB est obligatoire ; Redis n'est jamais source de vérité et ne doit pas faire échouer les requêtes.

Corrections détaillées :

- `spec.md` : US3 (rôle de Redis et priorité), FR-013 (déploiement Docker + cache-aside versionné obligatoire en démonstration, jamais source de vérité), NFR-004 (panne Redis sans indisponibilité des données), NFR-009 (obligatoire en démonstration, non requis pour la disponibilité), SC-006 (critère obligatoire avec Redis dans Docker), hypothèses et questions ouvertes (D-10 réduite aux paramètres).
- `docs/adr/ADR-007-redis-cache.md` : titre et statut **Accepted pour le principe** (Redis obligatoire en démonstration, déployé via Docker) ; TTL, invalidation, tag d'image et benchmark restent ouverts ; alternatives « Pas de Redis » rejetée au motif de l'exigence du professeur ; distinction démonstration / disponibilité.
- `specs/001-core-analytics/contracts/redis-cache.md` : statut, obligation de démonstration, distinction explicite, image officielle à tirer, fallback conservé.
- `docs/05-architecture.md`, `docs/06-data-schemas-and-api.md`, `specs/001-core-analytics/contracts/README.md`, `contracts/api.md` : Redis présenté comme service Docker obligatoire en démonstration, cache-aside ciblé, non critique pour la disponibilité.
- `docs/01-project-charter.md`, `docs/03-data-feasibility-report.md`, `docs/07-implementation-plan.md`, `docs/08-roadmap.md`, `docs/09-testing-and-validation-criteria.md`, `docs/10-open-decisions-and-risks.md`, `docs/11-glossary.md`, `docs/12-docker-environment.md`, `docs/README.md`, `README.md`, `docs/cahier-des-charges.md`, `.specify/memory/constitution.md`, `src/README.md`, `tests/README.md`, `scripts/README.md` : vocabulaire « optionnel / si retenu » remplacé ; critères V-08 et tests Redis rendus inconditionnels ; registre D-10 passé en **Décidé (partiel)** ; risque « image indisponible » reformulé comme risque de démonstration.
- Décisions explicitées : **D-10** = rôle et déploiement Docker tranchés (Redis obligatoire en démonstration) ; TTL, invalidation, benchmark et tag d'image restent ouverts. **D-02** = Docker tranché ; configuration de déploiement, dimensionnement et validation d'exécution en attente.

### 2.2 Docker (D-02)

- Toutes les formulations « cluster école ou Docker à décider » / « détails de déploiement à valider » ambigues ont été remplacées par : **D-02 tranchée (Docker)** ; configuration de déploiement, dimensionnement et validation d'exécution restent en attente.
- L'environnement n'est à aucun endroit déclaré opérationnel : aucun conteneur démarré/testé n'est revendiqué.

### 2.3 Rapport de finalisation

- Ajout d'une note d'état du dépôt en tête du rapport : la revue initiale n'a fait l'objet d'aucun commit/push par l'agent ; le porteur a ensuite committé le travail dans `71912cf` (2026-12-15 21:04:09 +0000), et `git status -sb` observait `## main...origin/main` sans divergence lors de cette passe.
- Section 7 reformulée (« aucun commit ni push effectué par l'agent lors de cette revue ») et recommandations/décisions Redis du rapport initial annotées comme remplacées par la présente passe, sans réécriture de l'historique.
- Aucun commit ni push n'a été effectué par l'agent pendant cette passe.

### 2.4 Sources Archify

- **Décision d'archivage :** les sources JSON éditables des quatre diagrammes Archify sont désormais **versionnées** dans `diagrams/sources/` (`architecture.candidate.json`, `dataflow.candidate.json`, `mongodb-collections.candidate.json`, `cache-aside-sequence.candidate.json`), copiées depuis `.archify/` le 2026-12-15.
- Les notes obsolètes de la source architecture (« 3 mappers + reducer », « cluster école ou Docker ») et la note Redis de la séquence cache-aside ont été corrigées dans les copies versionnées.
- Les HTML interactifs, reçus de validation et répertoires de sortie Archify restent locaux dans `.archify/` (ignoré par Git).
- `diagrams/README.md`, `README.md`, `docs/06-data-schemas-and-api.md`, `specs/001-core-analytics/plan.md` et `docs/cahier-des-charges.md` documentent les sources versionnées, la limite de reproductibilité (Archify/Chromium absents du PATH) et l'absence de régénération des SVG.

### 2.5 Numérotation des tâches

- **T019 restaurée** entre T018 et T020 : « Trancher D-13 à partir des résultats de T018 : consigner le format retenu, mettre à jour `contracts/mapper-reducer-contracts.md` et le registre des décisions ; aucun format imposé avant le benchmark. »
- T013 ajustée pour définir les critères d'évaluation avant T018/T019, sans chevauchement décisionnel.
- T016, T020, T052–T055, le checkpoint Phase 4 et les dépendances intègrent Redis comme service Docker obligatoire ; T020 inclut le driver Redis.
- La section Dépendances ne conditionne plus T052–T055 à une « disponibilité Redis » à confirmer, mais à D-10 (TTL/invalidation/tag d'image/benchmark) une fois l'image tirée.

### 2.6 Diagrammes et cohérence croisée

- `diagrams/docker-deployment.svg` : encart Redis « obligatoire en démo », image officielle à tirer, fallback, TTL/invalidation D-10 ; texte de description et notes de bas de page mis à jour.
- `diagrams/README.md` : sources versionnées, stratégie d'archivage, limite de reproductibilité, statut Redis/Docker actualisé.
- `docs/README.md` : ajout du présent rapport et statut ADR-007 mis à jour.

## 3. Décisions qui restent ouvertes

- **D-01** : période finale (2022–2025 ou sous-période).
- **D-03** : architecture finale des jobs Hadoop, sans nombre de mappers/reducers/jobs présupposé (profilage, contrainte professeur, benchmark).
- **D-04** : dimensionnement HDFS (block size, réplication, nœuds) après inventaire des ressources Docker et mesure des couches.
- **D-05** : seuils qualité et politique zones 264/265.
- **D-06** : fuseau horaire et DST.
- **D-07** : grain performance, médiane exacte, grain OD.
- **D-08** : index et validation `explain` MongoDB.
- **D-09** : frameworks API et dashboard.
- **D-10 (paramètres)** : TTL, politique d'invalidation, benchmark, tag de l'image Redis officielle. Le rôle et le déploiement Docker de Redis sont tranchés (obligatoire en démonstration).
- **D-11** : modèle, horizon et zones de prévision.
- **D-12** : période de référence et seuil minimal de variation.
- **D-13** : format d'échange Parquet → Hadoop Streaming.
- **D-14** : identification et déduplication (`trip_id`).
- **D-15** : authentification et accès API/dashboard.
- **D-02** : configuration de déploiement Docker, dimensionnement et validation d'exécution restent à réaliser (le choix Docker est tranché).
- **D-16** : hors périmètre initial (extension 2026 / autres taxis), à réévaluer après MVP.

Le principe « le nombre de mappers/reducers/jobs découle de l'analyse et des contraintes, jamais d'une supposition arbitraire » est conservé dans spec, ADR-004, recherche, plan, tâches, contrats et diagrammes.

## 4. Fichiers modifiés

**Créés :**
- `diagrams/sources/architecture.candidate.json`
- `diagrams/sources/dataflow.candidate.json`
- `diagrams/sources/mongodb-collections.candidate.json`
- `diagrams/sources/cache-aside-sequence.candidate.json`
- `docs/reviews/documentation-consistency-pass-2026-12-15.md` (présent rapport)

**Modifiés :**
- `README.md`
- `docs/README.md`
- `docs/01-project-charter.md`
- `docs/03-data-feasibility-report.md`
- `docs/05-architecture.md`
- `docs/06-data-schemas-and-api.md`
- `docs/07-implementation-plan.md`
- `docs/08-roadmap.md`
- `docs/09-testing-and-validation-criteria.md`
- `docs/10-open-decisions-and-risks.md`
- `docs/11-glossary.md`
- `docs/12-docker-environment.md`
- `docs/adr/README.md`
- `docs/adr/ADR-007-redis-cache.md`
- `docs/adr/ADR-009-execution-environment-and-orchestration.md`
- `docs/cahier-des-charges.md`
- `docs/reviews/documentation-finalization-2026-12-15.md`
- `diagrams/README.md`
- `diagrams/docker-deployment.svg`
- `specs/001-core-analytics/spec.md`
- `specs/001-core-analytics/plan.md`
- `specs/001-core-analytics/research.md`
- `specs/001-core-analytics/data-model.md`
- `specs/001-core-analytics/quickstart.md`
- `specs/001-core-analytics/tasks.md`
- `specs/001-core-analytics/analysis.md`
- `specs/001-core-analytics/checklists/requirements.md`
- `specs/001-core-analytics/contracts/README.md`
- `specs/001-core-analytics/contracts/redis-cache.md`
- `specs/001-core-analytics/contracts/api.md`
- `.specify/memory/constitution.md`
- `src/README.md`
- `tests/README.md`
- `scripts/README.md`

**Non modifiés mais impactés par la cohérence :**
- `docs/cahier-des-charges.pdf` : **non régénéré** (aucun outil PDF — pandoc/weasyprint/wkhtmltopdf/Chromium — n'était disponible sur le PATH). Il reflète l'état documentaire antérieur à la présente passe et peut encore mentionner Redis optionnel.
- `docs/adr/ADR-001` à `ADR-006`, `ADR-008`, `docs/02`, `docs/04`, `docs/13`, contrats `mapper-reducer-contracts.md` et `mongodb-collections.md` : aucun changement nécessaire à la lecture effectuée (hors `ADR-003` et `ADR-001`, déjà alignés sur Docker tranché).

## 5. Vérifications réellement exécutées

- **Recherches textuelles** (`grep`) sur tout le dépôt hors `.git`/`.archify`/`.specify`/`.opencode` : occurrences restantes de « Redis optionnel », « si retenu », « non indispensable », « rôle/TTL Redis », « D-10 ouvert », « D-02 ouvert/choix », « 3 mappers », « cluster école ou Docker ». Après corrections, plus aucune occurrence normative de ces formulations hors rapport historique de finalisation (annoté) et libellés non liés (médiane optionnelle D-07, champs optionnels MongoDB, volume Redis optionnel).
- **Validation des artefacts** : les 6 SVG de `diagrams/` se parsent en XML valide ; les 4 JSON de `diagrams/sources/` se parsent en JSON valide.
- **Liens Markdown** : vérification automatique des liens relatifs de tous les `.md` versionnés ; 0 lien cassé après création du présent rapport.
- **Numérotation des tâches** : séquence vérifiée dans `tasks.md` : T001..T044, T050..T055, T060..T065, T070..T076, T080..T088 ; **T019 présente**, T018 → T019 → T020 contigus.
- **Cohérence des identifiants** : D-01 à D-16 présents une seule fois dans `docs/10-open-decisions-and-risks.md` (relecture du registre).
- **État Git observé** (lecture seule) : `git log --oneline -5` → `71912cf`, `c055289`, `08f76ac`, `b27926e` ; `git status -sb` → `## main...origin/main` sans divergence avant cette passe ; aucune commande de commit/push exécutée.
- **Inventaire Docker** (lecture seule, `docker images`) : Redis toujours absent des images locales au moment de la passe ; aucune image tirée, aucun conteneur démarré.
- **Relecture ciblée** de `spec.md`, `ADR-007`, `ADR-009`, `contracts/redis-cache.md`, `docs/05`, `docs/06`, `docs/10`, `docs/12`, `cahier-des-charges.md`, `diagrams/README.md`.

## 6. Limites restantes

- **PDF du cahier des charges non régénéré** : `docs/cahier-des-charges.pdf` est antérieur à cette passe et peut contenir des formulations désormais remplacées (Redis optionnel). La cohérence complète du livrable PDF exige une régénération avec l'outil de production d'origine ou un outil équivalent, puis une vérification visuelle. En l'état, **la documentation n'est pas déclarée intégralement validée**.
- **SVG Archify non régénérés** : les sources JSON versionnées ont été mises à jour pour le contenu éditable, mais Archify/Chromium ne sont pas disponibles sur le PATH ; les SVG n'ont pas été réexportés. La limite est documentée dans `diagrams/README.md`. La régénération future devra être vérifiée (libellés, mise en page) avec les reçus Archify.
- **Redis non exécuté** : aucune image officielle Redis n'a été tirée, aucun conteneur Redis n'a été démarré, aucun test miss/hit/TTL/invalidation/fallback ni benchmark n'a été exécuté. L'exigence reste une obligation de démonstration à prouver (V-08).
- **Stack Docker et pipeline non exécutés** : HDFS, YARN, Hadoop Streaming, MongoDB, API, dashboard, prévision et conversion Parquet restent non implémentés/non testés ; rien dans cette passe ne constitue une preuve d'exécution.
- **Aucun profilage complet** des 48 fichiers ni benchmark de format d'échange n'a été exécuté ; les décisions D-01, D-03, D-04, D-05, D-06, D-13 restent ouvertes.
- **Aucun commit ni push** effectué par l'agent pendant cette passe ; les modifications restent dans l'espace de travail pour revue du porteur.

## Conclusion

La passe a supprimé les contradictions principales autour de Redis (obligatoire en démonstration via Docker, non critique pour la disponibilité des données), du choix Docker (tranché), de la numérotation des tâches (T019 restaurée) et de l'archivage des sources Archify (JSON versionnés). Elle ne marque pas la documentation comme pleinement validée : le PDF du cahier des charges reste antérieur à la passe, les SVG Archify n'ont pas été régénérés avec l'outil, et aucune exécution réelle (Docker, Redis, pipeline) n'a été effectuée.
