# Ingestion HDFS 2025 (`src/ingestion/`)

Implémentation de l'étape A (ingestion HDFS) de `docs/14-analytical-pipeline-architecture.md`,
réalisée par la Mission 004 le 2026-12-25. Elle ne modifie pas les sources, ne juge pas la
qualité métier (les règles D-05/D-06/D-14 sont implémentées dans `src/quality/`, Mission 009)
et n'écrit aucune agrégation.

## Fichiers

- `contracts.py` : constantes du périmètre 2025 (12 fichiers, 48 722 602 lignes,
  829 973 299 octets, 53 row groups, variante C 20 colonnes, lookup 265 lignes IDs 1..265),
  lecture du footer Parquet, empreinte de schéma, SHA-256 streaming, validation du lookup.
- `hdfs_utils.py` : adaptateur étroit Docker CLI (`docker cp`, `hdfs dfs -put/-get/-mv/-cat/-rm`)
  + WebHDFS (métadonnées `GETFILESTATUS`/`LISTSTATUS`). Aucun `libhdfs` ni client HDFS Python.
- `ingest_hdfs.py` : préflight, transfert sécurisé, vérification avant publication, publication
  temporaire → finale par renommage, idempotence, refus d'écrasement, manifeste et métriques.
- `verify_hdfs.py` : vérification indépendante (relecture HDFS, sources, manifeste).

Prérequis Python : Python 3.12 + `pyarrow==17.0.0` (comme `scripts/profile_data.py`) :

```bash
uv run --with pyarrow==17.0.0 --python 3.12 python -m src.ingestion.ingest_hdfs --preflight-only
uv run --with pyarrow==17.0.0 --python 3.12 python -m src.ingestion.ingest_hdfs
uv run --with pyarrow==17.0.0 --python 3.12 python -m src.ingestion.verify_hdfs
```

Options utiles : `--data-dir`, `--lookup`, `--hdfs-root` (défaut `/data/nyc_mobility`),
`--container` (défaut `nyc-mobility-hadoop`), `--run-id`, `--preflight-only`;
pour le vérificateur : `--run-id` (défaut : dernier manifeste `SUCCEEDED`/`ALREADY_INGESTED`),
`--json-out`.

## Procédure

1. **Préflight local** : les 12 fichiers 2025 exacts doivent être présents, lisibles, non vides ;
   taille, SHA-256 (octets d'origine, blocs de 1 MiB), footer Parquet (lignes, row groups,
   20 colonnes, types), schémas identiques, totaux conformes aux métadonnées D-01 ;
   lookup 265 lignes IDs 1..265. Toute divergence bloque avant écriture.
2. **Contrôle des cibles existantes** : chaque fichier final déjà présent est relu depuis HDFS
   et comparé à la source (taille, SHA-256, métadonnées). Identique → laissé intact ;
   différent → `OverwriteConflictError`, aucun écrasement, manifeste `FAILED`.
3. **Transfert** : fichiers manquants déposés séquentiellement via
   `docker cp` hôte → `/tmp/nyc-mobility-ingestion/...` du conteneur puis
   `hdfs dfs -put` (sans `-f`) dans `runs/{run_id}/tmp_ingestion/` (répertoires parents créés
   avant). Chaque fichier est relu depuis HDFS (`hdfs dfs -get` + `docker cp`), re-haché et ses
   métadonnées Parquet comparées avant `hdfs dfs -mv` vers `raw/yellow_taxi/year=2025/month=MM/`.
   Le lookup suit la même procédure vers `reference/taxi_zone_lookup/`.
4. **Nettoyage** : le répertoire temporaire du run est supprimé après vérification qu'il est vide ;
   aucun répertoire temporaire conteneur résiduel. En cas d'échec, nettoyage best-effort du
   temporaire et manifeste `FAILED` (rien publié) ou `PARTIAL` (publications partielles).
5. **Manifeste** : écrit localement puis déposé dans
   `/data/nyc_mobility/runs/{run_id}/ingestion_manifest.json` ; taille distante contrôlée.

## Reprise et idempotence

- Une relance crée un nouveau `run_id`. Les fichiers finaux identiques sont vérifiés et ignorés ;
  seuls les manquants sont transférés (reprise après interruption sans corruption).
- Si tous les fichiers et le lookup sont déjà présents identiques :
  `status=ALREADY_INGESTED`, `outcome=ALREADY_INGESTED`, `files_transferred=0`, aucun transfert.
- Un fichier final divergent n'est jamais écrasé ; un conflit est signalé et le run échoue.
- Aucun fichier temporaire n'est publié comme final avant contrôle complet.

## Manifeste (`ingestion_manifest.json`)

Champs principaux : `run_id`, `dataset`, `year`, `dataset_version` (`yellow_2025_v001`),
`schema_version` (`canonical_v1`), `status` (`SUCCEEDED`, `ALREADY_INGESTED`, `PARTIAL`,
`FAILED`), `outcome`, `started_at`, `completed_at`, `duration_seconds`, `host`, `ingestion_script`
(version + SHA-256), `config` + `config_hash`, `manifest_hdfs_path`, `files`, `reference`,
`totals`, `checks`, `resources`, `errors`.

Chaque entrée de `files` porte : mois, nom/chemin source, taille et mtime source, SHA-256 source,
lignes, row groups, colonnes, schéma complet + `schema_fingerprint`, chemin/taille/SHA-256 HDFS,
métadonnées HDFS, `transfer` (action, temps `docker cp`/`hdfs put`, débit), `verify` (temps de
relecture/hash, contrôles booléens), `publish` (`hdfs mv`), durée totale, statut et
`source_unchanged_after_transfer`. `reference` contient les contrôles propres au lookup.

## Vérification indépendante (`verify_hdfs.py`)

Relit le manifeste (`hdfs dfs -cat`), liste HDFS via WebHDFS (12 fichiers exacts sous `raw/`,
lookup exact sous `reference/`, aucun `tmp_ingestion`, `.part` ou `_COPYING_`), retélécharge chaque
fichier HDFS, recalcule SHA-256 et métadonnées Parquet, recalcule SHA-256/mtime/taille des sources
locales et compare manifeste/source/HDFS. Contrôle les totaux (12 fichiers, 48 722 602 lignes,
829 973 299 octets, 53 row groups, un seul schéma, lookup 265 lignes) et l'empreinte de
configuration du manifeste. Sortie non nulle au moindre écart.

## Limites mesurées

- Le démarrage JVM par commande `hdfs dfs` (plusieurs secondes) domine le débit des petits
  fichiers ; `WebHDFS OPEN` redirige vers le hostname interne du DataNode, non résoluble depuis
  l'hôte, d'où l'usage de la CLI pour la relecture des fichiers et des petits manifestes.
- Le contrôle SHA-256 complet impose une relecture intégrale du corpus (~0,83 Go) : mesuré à
  ~110 s pour la vérification indépendante des 12 fichiers + lookup via `hdfs dfs -get`.
- Le pic mémoire Python est borné (~58 MiB mesurés) car les fichiers sont transférés par flux ;
  les JVM HDFS du conteneur ne sont pas comptées dans `ru_maxrss`.
- `/data/nyc_mobility` (ADR-003) diffère de la structure simplifiée `/nyc-taxi/...` évoquée comme
  candidate dans l'énoncé de mission ; le contrat ADR-003 existant a été conservé et
  `--hdfs-root` reste paramétrable si un autre chemin était exigé.
