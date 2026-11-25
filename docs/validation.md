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
