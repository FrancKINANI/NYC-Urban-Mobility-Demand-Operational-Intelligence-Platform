# Migration Kiri — démonstration publique (à venir)

**Statut :** **prévue, non exécutée** au 2026-12-31. La démonstration actuelle reste **locale et limitée à `127.0.0.1`** (D-15). Ce document prépare la migration future vers **Kiri** pour obtenir une URL publique de démonstration en classe ; aucune commande n'a été lancée, aucun contexte Docker, port, domaine ou service n'a été modifié.

## Objectif

Exposer l'API FastAPI et le dashboard React/TypeScript/Recharts via une URL publique Kiri pour la démonstration, sans déplacer les données ni relancer le pipeline Hadoop. La migration concerne l'exécution des services de lecture (API + frontend) et, si nécessaire, l'accès aux conteneurs MongoDB/Redis par le contexte Docker Kiri.

## Préparation prévue (commandes fournies, non exécutées)

```bash
yay -S kiri-lite-bin
sudo kiri host-access $USER
docker context create kiri --docker host=unix:///run/kiri/docker.sock
docker context use kiri
```

Vérifications à faire au moment de la migration : disponibilité de `kiri`, accès utilisateur au socket Docker géré par Kiri, création du contexte `kiri` sans écraser le contexte local, puis `docker context ls` / `docker ps` pour confirmer le bon daemon. Retour arrière : `docker context use default`.

## Points de vigilance avant exposition publique

1. **D-15** : le MVP actuel est sans authentification et CORS limité aux origines locales (`127.0.0.1:5173`, `localhost:5173`). Toute exposition publique exige une revue explicite : URL/domaine Kiri, CORS restreint aux origines publiques retenues, éventuelle protection d'accès, absence d'endpoint d'administration ou de lancement de jobs.
2. **Services** : API et frontend ne sont pas encore conteneurisés (`docker-compose.dev.yml` ne contient que Hadoop, MongoDB et Redis). La migration Kiri devra préciser si l'API/frontend sont lancés comme processus hôtes ou via de nouvelles images/Compose, sans modifier les volumes existants.
3. **Données** : MongoDB reste la source de vérité ; Redis reste un cache volatile. Ne pas exposer MongoDB, Redis, HDFS/YARN ou les UIs Hadoop publiquement ; conserver les secrets hors Git.
4. **Prévision** : les prévisions publiées sont **rétrospectives 2025** (origine `2025-10-31T23:00`, cibles `2025-11-01`), pas une estimation 2026 ; la mention obligatoire doit rester affichée sur la vue Forecast publique.
5. **Validation** : après migration, vérifier `/health`, les 8 endpoints GET, les 5 vues du dashboard, le cache Redis (hit/miss/fallback) et l'absence de débordement mobile, puis archiver les preuves dans `reports/evidence/`.

## Hors périmètre de la finalisation actuelle

Cette migration reste **planifiée** : elle sera exécutée et documentée par une mission dédiée après validation de l'accès Kiri et de la politique de sécurité publique. Le présent dépôt conserve le fonctionnement local vérifié (`uvicorn` + `vite` sur loopback).
