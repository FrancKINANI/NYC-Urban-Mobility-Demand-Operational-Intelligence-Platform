# Correctif runtime `snappy-java` des images Hadoop — 2026-12-30

**Date :** 2026-12-30
**Statut :** **corrigé, vérifié, commité et poussé** — modifications livrées sur `origin/main` le 2026-12-30 (rapport inclus dans le commit de livraison).
**Périmètre :** images runtime `nyc-mobility-hadoop:3.5.0` (dev) et `nyc-mobility-hadoop-lab:3.5.0` (Lab B), construites depuis `apache/hadoop:3.5.0`.
**Références :** risque tracé dans `docs/10-open-decisions-and-risks.md` §3 ; limites historiques dans `docs/reviews/mission010-global-audit-report.md` §C et `docs/reviews/mission010c-final-closure-report.md` §E.1 (état au 2026-12-30 avant correctif).

## 1. Problème

Les images runtime embarquaient encore `snappy-java 1.1.10.4`, alors que les poms et jars shaded du code analytique utilisent déjà `snappy-java 1.1.10.9` :

- `/opt/hadoop/share/hadoop/common/lib/snappy-java-1.1.10.4.jar`
- `/opt/hadoop/share/hadoop/hdfs/lib/snappy-java-1.1.10.4.jar`
- copie imbriquée `WEB-INF/lib/snappy-java-1.1.10.4.jar` dans `/opt/hadoop/share/hadoop/yarn/hadoop-yarn-applications-catalog-webapp-3.5.0.war`

Versions concernées par les CVE commentées dans les poms : CVE-2025-67721 et CVE-2026-93451/93452/108106/116590. Requête OSV API le 2026-12-30 : `org.xerial.snappy:snappy-java` `1.1.10.4` → 4 avis (GHSA-gwq9-9ffj-mvrv, GHSA-pm27-vjq7-f5fv, GHSA-q233-g92q-qxp6, GHSA-xqrx-qh46-34m7) ; `1.1.10.9` → aucun avis.

## 2. Modifications appliquées

- `docker/hadoop/Dockerfile` et `docker/hadoop-multinode/Dockerfile` :
  - suppression de `snappy-java-*.jar` dans `common/lib` et `hdfs/lib` ;
  - téléchargement de `snappy-java-1.1.10.9.jar` depuis Maven Central et vérification SHA-256 `35228628442e4b9797681c7cbd3b26594f6da3379159dbd0cb07094ed3aece0d` (2 448 456 octets) ;
  - installation d'une copie unique dans `/opt/hadoop/share/hadoop/common/lib/snappy-java-1.1.10.9.jar` (mode `0644`), répertoire déjà présent dans `hadoop classpath` ;
  - remplacement de la copie imbriquée dans le WAR YARN `hadoop-yarn-applications-catalog-webapp-3.5.0.war` par `WEB-INF/lib/snappy-java-1.1.10.9.jar`, avec contrôles `jar tf` en fin de build (présence 1.1.10.9, absence 1.1.10.4).
- `docker-compose.lab-multinode.yml` : ajout de `build.network: host` sous `x-lab-common.build`, comme pour le build dev, afin que la résolution Maven Central fonctionne pendant le build sur cette machine. Aucun service, port, volume ni réseau d'exécution modifié.
- Aucun POM, aucune version de dépendance analytique, aucun code applicatif, aucune donnée HDFS/MongoDB modifié.

## 3. Images reconstruites et conteneurs

| Image | Ancien ID | Nouvel ID / digest | Créée |
|---|---|---|---|
| `nyc-mobility-hadoop:3.5.0` | `sha256:8622e2a78cbcfe0626fdbba4e3321caca7ed6b11d27c8d947c3a99a9b3506765` | `sha256:46057d0a9b42355669f68b106a86a8015e62de3b2ca87f0691c44852f4ceb9bb` | 2026-12-30T15:35:42Z |
| `nyc-mobility-hadoop-lab:3.5.0` | `sha256:b936221baffb21d9f897f7378c7e180048340b2fa05fd330d45697aa77f2af1f` | `sha256:a0efe09521737363d65757c9725bed843cbf465e0a7a48a31d3a23c85af7ea1a` | 2026-12-30T15:35:59Z |

- **Lab B** : `docker compose -f docker-compose.lab-multinode.yml --profile b up -d --no-build --force-recreate` ; `nyc-mobility-lab-master`, `nyc-mobility-lab-worker1`, `nyc-mobility-lab-worker2` recréés sur `a0efe095…`, `healthy`. Aucun `down -v`, aucun volume supprimé ou modifié.
- **Dev** : `nyc-mobility-hadoop` recréé avec `up --no-start --no-build --force-recreate hadoop` sur `46057d0a…`, laissé arrêté (`Created`) pour ne pas ajouter la charge mémoire de la stack dev à Lab B ; les 5 volumes `hadoop_*` sont inchangés. Redis et MongoDB non touchés (`nyc-mobility-mongodb` `healthy`).

## 4. Vérifications

### 4.1 Présence et intégrité du jar

- Les deux images contiennent uniquement `/opt/hadoop/share/hadoop/common/lib/snappy-java-1.1.10.9.jar` avec SHA-256 `35228628…e0d`.
- Le WAR YARN contient `WEB-INF/lib/snappy-java-1.1.10.9.jar` et plus `snappy-java-1.1.10.4.jar`.
- Scan Trivy 0.77.0 des deux images finales (table et JSON) : `snappy-java 1.1.10.9` → **0 vulnérabilité** remontée (`snappy-java` absent des résultats de vulnérabilités).

### 4.2 Non-régression fonctionnelle

- Smoke test Java `Snappy.compress` / `Snappy.uncompress` dans les deux images : `snappy=1.1.10.9 roundtrip=OK compressed=68 original=65`.
- Lecture Parquet compressé SNAPPY (5 lignes, fixture PyArrow) via `parquet-hadoop` dans les deux images : `parquet_snappy_rows=5`, `CodecPool … Got brand-new decompressor [.snappy]`, `snappy=1.1.10.9`.
- Lab B après recréation :
  - NameNode identité inchangée (`namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`, `cTime=1798500169729`, `layoutVersion=-67`) ; seule la ligne d'en-tête datée du fichier `VERSION` a changé (`#Tue Dec 29 17:23:53 UTC 2026` → `#Wed Dec 30 15:30:17 UTC 2026`), aucun formatage ;
  - HDFS : safemode OFF, 2 DataNodes LIVE, 0 bloc sous-répliqué, listing `/` identique avant/après, `/data/nyc_mobility` identique (`79` fichiers, `65` répertoires, `5 282 862 461` octets) ;
  - YARN : 2 NodeManagers (`worker1`, `worker2`) `RUNNING`.
- Tests Python : `.venv/bin/python -m pytest -q` → **87 passed, 5 skipped** (2,10 s) ; tests d'intégration HDFS opt-in contre Lab B → **5 passed** (281,09 s).
- `git diff --check` OK ; `docker compose config --quiet` OK pour dev et Lab B (profils `b` et `c`).
- Aucun test Maven relancé : aucun POM, aucune source Java ni jar analytique modifié. Le jar `parquet-hadoop` existant a été utilisé pour le smoke test Parquet.

### 4.3 Scan de sécurité et limites

Les scans Trivy des images finales confirment la correction `snappy-java`, **mais l'image n'est pas exempte d'autres vulnérabilités** : le scan remonte encore des findings de l'image de base `apache/hadoop:3.5.0` et de paquets Ubuntu, non traités par ce correctif ciblé. Ordres de grandeur (image Lab B, Trivy 0.77.0) :

- OS Ubuntu : 13 HIGH, 1 042 MEDIUM, 78 LOW (ex. `openssl`, `libssl3t64`, `glibc`, `apt`, `libbrotli1`, `dbus`) ; image dev : 13 HIGH, 1 036 MEDIUM, 78 LOW ;
- jars/langages : 12 CRITICAL, 211 HIGH, 183 MEDIUM, 6 LOW (ex. `netty-handler`, `bcprov-jdk18on`, `httpclient5`, `kafka-clients`, `jackson-databind`, `guava`) ;
- aucun de ces findings ne concerne `snappy-java`.

La stack n'est donc **pas déclarée exempte de vulnérabilités** ; les vulnérabilités résiduelles de l'image de base sont tracées dans `docs/10-open-decisions-and-risks.md` §3. Les scans sont locaux, non exécutés par la CI, et les sorties brutes ne sont pas versionnées.

## 5. Documentation mise à jour

- `docs/10-open-decisions-and-risks.md` : risque `snappy-java` clos, risque résiduel image de base ajouté, journal et prochaines actions mis à jour.
- `docs/12-docker-environment.md` : image Hadoop reconstruite, digests, `snappy-java 1.1.10.9`, build réseau Lab B, état des conteneurs.
- `docs/README.md`, `docs/reviews/README.md`, `reports/README.md`, `diagrams/README.md`, `poc/parquet-hadoop/README.md` : index et mentions du correctif runtime synchronisés.
- Les rapports datés `mission010-global-audit-report.md` et `mission010c-final-closure-report.md` conservent l'état historique à leur date ; le présent rapport et `docs/10` font foi pour l'état courant.

## 6. État Git

Fichiers modifiés/créés : `docker/hadoop/Dockerfile`, `docker/hadoop-multinode/Dockerfile`, `docker-compose.lab-multinode.yml`, `docs/10-open-decisions-and-risks.md`, `docs/12-docker-environment.md`, `docs/README.md`, `docs/reviews/README.md`, `reports/README.md`, `diagrams/README.md`, `poc/parquet-hadoop/README.md`, `docs/reviews/runtime-snappy-java-remediation-2026-12-30.md`. **Travail commité et poussé sur `origin/main` le 2026-12-30.**
