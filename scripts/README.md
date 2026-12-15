# Scripts — placeholder

Aucun script de pipeline n'est encore ajouté. Les vérifications de faisabilité du 2026-12-15 ont été réalisées avec des scripts ponctuels hors dépôt (requêtes HTTP HEAD, lecture Range des footers Parquet avec `pyarrow`, inspection de 3 fichiers échantillons). L'inventaire Docker a été fait par commandes `docker images` / `docker image inspect` / inspection de la configuration de l'image, sans déployer de service.

Scripts futurs possibles (à créer lors de l'implémentation, avec documentation et tests) :
- vérification de disponibilité / téléchargement des fichiers TLC ;
- profilage complet des fichiers ;
- lancement de la stack Docker et vérification des healthchecks ;
- conversion Parquet → format d'échange Hadoop Streaming ;
- orchestration HDFS / Hadoop Streaming ;
- publication MongoDB / benchmark Redis (obligatoire en démonstration).

Ne pas ajouter de script non testé ou présenté comme exécuté.
