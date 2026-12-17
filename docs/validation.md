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

## Phase GitLab Runner — 30 novembre 2026

- Incident préalable : OOM global sur Arch à 09:05:39, QEMU tué avec anon-rss 8404996 kB. VM redémarrée ; SSH pong, vérification GitLab ok=3 changed=0 failed=0. Swap hôte proposé, activation non attestée.
- Découverte Runner : filtre API name=alpine-v ajouté après une première assertion en échec. Tag alpine-v19.6.1 et digest sélectionnés.
- Préparation : ok=5 changed=2 failed=0.
- Déploiement initial : ok=7 changed=1 failed=0 ; image téléchargée, réseau et conteneur créés.
- Version constatée : 19.6.1, révision 9afb29f8, linux/amd64.
- Docker stats au repos : Runner 20,65 Mio ; GitLab 3,782 Gio.
- Deuxième déploiement :

```text
runner_deployment.actions: []
gitlab : ok=7 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
```

- Vault : en-tête AES256 observé, répertoire secrets exclu.
- Découverte Alpine : ok=5 changed=0 failed=0 ; version 3.24.4 sélectionnée.
- Enregistrement initial : 

```text
gitlab : ok=9 changed=3 unreachable=0 failed=0 skipped=1 rescued=0 ignored=0
```

- Vérification GitLab Runner réussie via Ansible ; second enregistrement non attesté.

### Pipeline GitLab #1

Projet test-docker-runner, branche main, commit c9e59bea : statut Passed. Premier job test-environment : 22 s, 0 s d'attente, timeout 10 min. Logs : Docker executor, default image, Alpine 3.24.4 et digest attendu, pull policy if-not-present, récupération du dépôt, Job succeeded. Le pipeline contient trois stages test/build/validate et un transfert d'artifact ; les logs détaillés des deux derniers jobs n'ont pas été fournis.

Le helper observé est x86_64-v19.6.1, sélectionné automatiquement. free -m affiche 7947 Mio (mémoire de la VM), ce qui ne valide pas les limites du job. À vérifier dans le conteneur sur cgroups v2 : /sys/fs/cgroup/memory.max (536870912 attendu) et /sys/fs/cgroup/cpu.max (ratio quota/période = 1 attendu).

Code Runner et pipeline reconstruits depuis les commandes partagées, pas depuis une copie directe du contrôleur. Aucun token, Vault, config.toml ni log brut publié.

## Validation Proxmox — 16 décembre 2026

Cible Debian 13 Trixie, alias `gitlab_proxmox`, IP 10.2.1.23/24. Contrôleur debian1, compte ansible, clone distinct `~/lab-gitlab-proxmox` de la branche feature/gitlab-proxmox (commit testé : 1326b99). Ansible Core 2.19.11 et Python 3.13.5. Ressources observées : 15 Gio RAM (14 disponibles), 4 vCPU, 4,1 Gio swap, environ 70 Gio libres sur /. Seul le port 22 écoutait avant installation.

- SSH direct root refusé ; compte initial humain avec sudo validé par `sudo whoami` (root).
- DNS non configurés puis résolveurs publics inopérants ; correction avec les DNS internes autorisés. Route par défaut et ping IP fonctionnels. Persistance du DNS à vérifier après redémarrage.
- Bootstrap Proxmox : `ok=8 changed=5 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0`. SSH par clé (pong) et élévation de privilèges (UID 0) confirmés.
- Dépôt Docker : un premier rafraîchissement APT a échoué, signatures OpenPGP signalées comme créées après la date de vérification. Correction de l'heure sur la cible puis nouvelle exécution réussie, selon retour utilisateur. Synchronisation NTP durable à confirmer ; aucun contournement de vérification APT recommandé.
- Docker Engine/CLI 29.10.1 (API 1.57), Containerd 2.4.2, runc 1.5.3, Compose 5.8.0, Buildx 0.39.1 : sorties terminal confirmées. Les cinq paquets Docker sont en hold et le service Docker est actif.
- Installation de la collection, syntaxe et phase prepare GitLab CE signalées réussies par l'utilisateur. La sortie du déploiement GitLab CE (HTTP 200, état conteneur) n'a pas été fournie ; ne pas considérer cette phase comme validée. Runner, enregistrement et pipeline sur Proxmox non attestés à ce stade.

L'ancien GitLab Vagrant n'était pas ciblé par ces commandes. Les résultats documentent le commit testé avant les garde-fous ajoutés ensuite. Ces derniers doivent être vérifiés sur le contrôleur avant un nouveau déploiement.

## Préparation du Runner dédié — 17 décembre 2026

VM Debian 13 Trixie, hostname Gitlab-runner1, IP 10.2.1.24/24. Le passage de DHCP à IP statique avait laissé deux IPv4 sur ens18 ; le redémarrage a confirmé la présence exclusive de l'IP statique et d'une route par défaut correcte. Le DNS a dû être renseigné à nouveau après redémarrage ; résolution Debian confirmée. Date et heure locales/UTC cohérentes après redémarrage, NTP inactif (synchronisation durable à rétablir). Compte humain git-runner1 : sudo confirmé par `sudo whoami` → root. Bootstrap Ansible, Docker, déploiement et enregistrement du Runner non encore attestés. Le serveur GitLab CE existant n'est pas modifié par la préparation de cette VM.
