"""Mission 005 — socle de préparation/qualité par lots (étape B, sans règles de production).

Contenu :
- `canonical` : schéma canonique `canonical_v1` et harmonisation variante C → canonique ;
- `batches` : lecture/écriture Parquet par lots bornés, y compris téléchargement borné HDFS ;
- `profile` : profilage incrémental par lots (nulls, bornes, zones 264/265) ;
- `partition` : mécanique de séparation valide/rejeté et réconciliation, sans règle métier par défaut ;
- `prepare_batches` : CLI d'échantillon borné avec mesures (pas de traitement B de production) ;
- `hdfs_layout` : création/idempotence des répertoires HDFS de l'architecture ADR-003.

Les règles bloquantes/flags (D-05), la politique temporelle/DST (D-06) et la déduplication
(D-14) restent ouvertes : aucun seuil métier n'est appliqué ici.
"""

QUALITY_SCRIPT_VERSION = "1.0.0"
