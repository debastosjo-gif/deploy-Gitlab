# Validation du laboratoire — 25 novembre 2026

Résultats observés dans le terminal du TP original, pas dans cette archive reconstruite.

- Bootstrap : connexion SSH par clé réussie ; commande Ansible avec `become` retourne `root`.
- Découverte APT : `ok=8 changed=4 unreachable=0 failed=0`.
- Docker Engine/CLI 29.10.1, Containerd 2.4.2, Buildx 0.39.1, Compose 5.8.0.
- `apt-mark showhold` : containerd.io, docker-buildx-plugin, docker-ce, docker-ce-cli, docker-compose-plugin.
- `daemon.json` : live-restore true, json-file, max-size 10m, max-file 3.
- Deuxième exécution `ansible-playbook docker.yml --tags install` :

```text
gitlab : ok=9 changed=0 unreachable=0 failed=0 skipped=1 rescued=0 ignored=0
```

Le saut correspond à la liste vide `docker_users`. Le test concerne le tag `install` uniquement ; le rafraîchissement APT du tag `repository` peut signaler un changement.

84 paquets système non mis à jour : maintenance séparée à prévoir.

## Phase GitLab — 30 novembre 2026

- Découverte Docker Hub : tag 19.6.2-ce.0 et digest sélectionnés ; collection community.docker 4.7.0.
- VM : 7,8 Gio RAM, 7,3 Gio disponibles avant déploiement, sans swap ; 92 Gio libres sur disque virtuel.
- Syntaxe et liste des tâches deploy validées.
- Préparation : ok=5 changed=2 failed=0 ; Compose généré et validé.
- Déploiement initial : image téléchargée, réseau et conteneur créés et démarrés. Préparation inchangée lors de cette exécution.
- Docker ps : Up (healthy). Logs /help HTTP 200.
- Premier playbook : ok=7 changed=1 failed=1, car /-/readiness retourne HTTP 404 depuis l'adresse réseau. Aucun redéploiement requis pour corriger le test.
- Test curl -I /users/sign_in depuis le contrôleur : HTTP 200 ; écran de configuration de profil administrateur observé.
- Correctif versionné : gitlab_healthcheck_path = /users/sign_in ; correctif appliqué et vérifié dans le TP original.
- Tests Git SSH et restauration : non encore attestés.

### Validation finale après correction

`ansible-playbook gitlab.yml --tags verify`

```text
gitlab : ok=3 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
```

`ansible-playbook gitlab.yml --tags deploy`

```text
 gitlab_deployment.actions: []
 gitlab : ok=9 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
```

Les répertoires persistants, le fichier Compose et le déploiement sont restés inchangés. Le contrôle HTTP a réussi. Idempotence confirmée pour le tag deploy dans cet état du lab ; aucun téléchargement ni recréation signalés par Compose.

Code reconstruit à partir des extraits de conversation, sans accès direct au contrôleur. Aucun mot de passe, cookie de session ni log brut publié.
