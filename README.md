# Lab GitLab — Infrastructure as Code avec Vagrant et Ansible

> Formation Administrateur DevOps | AFPA | Debian 13 Trixie · KVM/libvirt · Ansible · Docker Engine

**État du TP original avant automatisation du bootstrap : Docker Engine, GitLab CE et GitLab Runner déployés et idempotence des déploiements confirmée ; premier pipeline GitLab CI réussi. Idempotence de l'enregistrement et limites cgroups à vérifier.**

## Objectif

Construire un environnement reproductible, modulaire et administrable par Ansible sans intervention manuelle sur le serveur cible. Les paramètres sont séparés de la logique, les versions des cinq paquets Docker sont sélectionnées explicitement et protégées contre les mises à jour non planifiées. Aucun tag `latest` n'est prévu.

Pour déployer la même pile sur les VM Debian déjà créées sous Proxmox depuis le contrôleur `debian1`, suivre **exclusivement** le [guide Proxmox](proxmox/README.md). Ne jamais exécuter `vagrant provision gitlab` pour cibler Proxmox : cette commande agit sur le GitLab Vagrant local.

Sur cette branche, l'inventaire par défaut est vide par sécurité. `docker_hosts` regroupe les serveurs et Runners, `gitlab_servers` cible GitLab CE et `gitlab_runners` cible les Runners. Dans le lab Vagrant, la même VM `gitlab` appartient aux deux groupes ; dans Proxmox, ils sont séparés. Toutes les commandes du lab local ci-dessous spécifient `-i inventory/hosts.yml --limit gitlab` (ou le groupe pour les commandes ad hoc).

## Architecture

```mermaid
flowchart TD
  A[Hôte Debian 13 Trixie] --> B[Vagrant + libvirt]
  B --> C[debian1 - contrôleur Ansible]
  B --> D[gitlab - Debian 13]
  A -->|Bootstrap Ansible via Vagrant| D
  C -->|SSH + sudo| D
  D --> E[Docker Engine + Compose]
  E --> F[GitLab CE 19.6.2]
  E --> G[GitLab Runner 19.6.1]
  F <-->|HTTP| G
  G --> H[Jobs Docker - Alpine 3.24.4]
```

| Machine | RAM | vCPU | Fonction |
|---|---:|---:|---|
| debian1 | 1 Gio | 1 | Contrôleur Ansible |
| gitlab | 8 Gio | 4 | Hôte Docker ; disque virtuel 100 Gio |

Le disque est alloué dynamiquement : contrôler l'espace physique sur l'hôte. Les adresses DHCP ne sont pas inscrites dans le dépôt. L'environnement autonome proposé ici ne crée que ces deux VM, contrairement au laboratoire original qui comprend quatre autres VM arrêtées.

## Arborescence

```text
lab-gitlab/
├── Vagrantfile
├── infra.yml
├── ansible.cfg
├── docker.yml
├── gitlab.yml
├── gitlab-runner.yml
├── requirements.yml
├── provisioning/
│   ├── controller.sh
│   ├── bootstrap.yml
│   └── vars/bootstrap.yml
├── inventory/
│   ├── hosts.yml
│   ├── empty.yml
│   ├── proxmox.yml
│   ├── group_vars/
│   │   ├── all.yml
│   │   ├── docker_hosts.yml
│   │   ├── gitlab_servers.yml
│   │   └── gitlab_runners.yml
│   └── host_vars/gitlab.yml
├── roles/
│   ├── docker_engine/
│   │   ├── defaults/main.yml
│   │   ├── tasks/{main,repository,versions,install}.yml
│   │   ├── handlers/main.yml
│   │   └── templates/{docker.sources,daemon.json}.j2
│   ├── gitlab/
│   │   ├── defaults/main.yml
│   │   ├── tasks/{main,versions,prepare,deploy,verify}.yml
│   │   └── templates/compose.yml.j2
│   └── gitlab_runner/
│       ├── defaults/main.yml
│       ├── tasks/{main,versions,job_versions,prepare,deploy,register}.yml
│       └── templates/{compose.yml,registration.toml}.j2
├── proxmox/ (guide, bootstrap et précontrôles serveur/Runner)
├── examples/test-docker-runner/.gitlab-ci.yml
└── docs/validation.md
```

## Prérequis

Hôte Debian 13 Trixie avec virtualisation matérielle, Vagrant, KVM/libvirt, plugin vagrant-libvirt, Ansible, SSH et accès aux dépôts Debian/Docker. Prévoir suffisamment de RAM et d'espace disque. Vérifier `vagrant --version`, `vagrant plugin list`, `ansible --version`, `free -h`, `df -h`.

## 1. Démarrage du lab à deux VM

Depuis le répertoire contenant le Vagrantfile, avec le provider libvirt et VirtioFS disponibles, exécuter sur l’hôte

```bash
vagrant validate
vagrant up --provider=libvirt
```

Si les deux VM existent déjà et sont démarrées, appliquer les changements avec `vagrant provision`. Pour des VM arrêtées, utiliser `vagrant up --provision`. Conserver le répertoire .vagrant existant. Ne pas remplacer un Vagrantfile qui contient d’autres VM.

Le démarrage est séquentiel. Le compte ansible de debian1 conserve sa clé privée. Le provisionneur Ansible de l’hôte utilise l’inventaire Vagrant et délègue à debian1 la lecture de la clé publique. Il met à jour la ligne marquée ansible@debian1 sur gitlab. Les entrées non marquées restent en place, y compris les anciennes clés du lab à examiner lors d’une rotation.

Le projet est copié dans /home/ansible/lab-gitlab sur debian1. Modifier les sources sur l’hôte, les fichiers de même nom sont remplacés au provisionnement. Les fichiers supprimés sur l’hôte ne sont pas purgés. Les secrets du Runner doivent rester hors du partage VirtioFS qui expose le dossier du projet à debian1. Aucun fichier controller.pub intermédiaire n’est requis.

## 2. Contrôle depuis debian1

Le bootstrap récupère l’adresse IPv4 libvirt et la clé publique du service SSH via Vagrant. Le compte ansible utilise ~/.ssh/gitlab_lab_ip et ~/.ssh/gitlab_lab_known_hosts. La variable GITLAB_IP reste prioritaire si elle est définie. Le test final exécute une commande avec élévation de privilèges depuis debian1 et échoue si l’UID est différent de 0.

```bash
vagrant ssh debian1
sudo -iu ansible
cd ~/lab-gitlab
ansible-inventory -i inventory/hosts.yml --graph
ansible -i inventory/hosts.yml gitlab -m ping
ansible -i inventory/hosts.yml gitlab -b -m command -a 'whoami'
```

Après une modification des rôles, une nouvelle IP ou une recréation de debian1 seule, exécuter `vagrant provision gitlab` depuis l’hôte avec les deux VM en marche. La commande synchronise les fichiers et actualise la cible. Le lab suppose une adresse IPv4 directe entre VM sur le réseau de gestion libvirt. Les déploiements applicatifs restent séparés.

## 3. Découvrir les versions et installer Docker

```bash
ansible-playbook -i inventory/hosts.yml --limit gitlab docker.yml --syntax-check
ansible-playbook -i inventory/hosts.yml --limit gitlab docker.yml --tags repository,versions
```

Le rôle configure un dépôt APT deb822 signé, déduit distribution et architecture des facts Ansible, puis interroge `apt-cache madison`. La découverte n'installe pas Docker.

Versions sélectionnées lors du TP du 25 novembre 2026 (canal stable du dépôt cible) :

| Paquet | Version APT |
|---|---|
| docker-ce | `5:29.10.1-1~debian.13~trixie` |
| docker-ce-cli | `5:29.10.1-1~debian.13~trixie` |
| containerd.io | `2.4.2-4~debian.13~trixie` |
| docker-buildx-plugin | `0.39.1-1~debian.13~trixie` |
| docker-compose-plugin | `5.8.0-1~debian.13~trixie` |

Les versions Docker sont dans `inventory/group_vars/docker_hosts.yml`, et non dans les tâches. Si une version n'est plus disponible, sélectionner une nouvelle combinaison explicitement après découverte et simulation.

```bash
ansible-playbook -i inventory/hosts.yml --limit gitlab docker.yml --tags install
```

Le rôle vérifie que les versions sont renseignées, simule l'installation APT, installe les paquets exacts, applique le verrouillage, génère `daemon.json` via Jinja2 et active le service. Un handler redémarre Docker si sa configuration change.

## 4. Vérifications et idempotence

```bash
ansible -i inventory/hosts.yml gitlab -b -m command -a 'docker version'
ansible -i inventory/hosts.yml gitlab -b -m command -a 'docker compose version'
ansible -i inventory/hosts.yml gitlab -b -m command -a 'docker buildx version'
ansible -i inventory/hosts.yml gitlab -b -m command -a 'apt-mark showhold'
ansible -i inventory/hosts.yml gitlab -b -m command -a 'cat /etc/docker/daemon.json'
ansible-playbook -i inventory/hosts.yml --limit gitlab docker.yml --tags install
```

Résultat effectivement observé sur le TP original : `ok=9 changed=0 unreachable=0 failed=0 skipped=1 rescued=0 ignored=0`. Voir [les preuves de validation](docs/validation.md).

## Sécurité et maintenance

- Aucun secret ni clé privée versionné ; les clés publiques locales et les métadonnées Vagrant sont ignorées.
- Compte Ansible avec sudo sans mot de passe pour ce laboratoire isolé : à durcir en production.
- Pas d'ajout au groupe Docker par défaut (privilèges équivalents à root).
- Rotation des journaux Docker : trois fichiers de 10 Mo par conteneur ; live-restore activé.
- Les holds APT bloquent également les correctifs de sécurité Docker. Pour une mise à jour, planifier une fenêtre, vérifier les versions, déverrouiller explicitement les paquets concernés, modifier les variables, simuler, installer, reverrouiller et tester. La procédure de déverrouillage n'est pas automatisée dans cette version ; `docker_hold_packages: false` ne retire pas les holds existants.
- Les dépendances transitives et la box Vagrant ne sont pas intégralement verrouillées : reproductibilité des cinq paquets Docker, pas de l'intégralité du système.

## 5. Déploiement GitLab CE

Depuis le contrôleur, après installation Docker :

```bash
ansible-galaxy collection install -r requirements.yml
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab.yml --syntax-check
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab.yml --tags versions
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab.yml --tags prepare
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab.yml --tags deploy
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab.yml --tags verify
```

Image GitLab CE 19.6.2-ce.0 sélectionnée explicitement avec digest SHA256 dans les variables du groupe. La découverte ne modifie pas cette sélection. Le template Compose monte les trois répertoires persistants sous /opt/gitlab, publie HTTP 8929 et SSH Git 2424, et limite les ressources applicatives. Aucun docker run ni latest.

Le contrôle HTTP utilise /users/sign_in : le contrôle initial /-/readiness retournait 404 malgré un conteneur healthy. Le test HTTP 200 et l'écran de configuration administrateur ont été observés. Après correction, `--tags verify` retourne `ok=3 changed=0 failed=0` et `--tags deploy` retourne `ok=9 changed=0 failed=0`, avec `gitlab_deployment.actions: []`. Voir [les preuves de validation](docs/validation.md).

Accès : http://ADRESSE_IP_DE_GITLAB:8929. Compte initial root ; récupérer le mot de passe localement dans /opt/gitlab/config/initial_root_password (sudo), ne jamais le publier, le changer immédiatement. HTTP sans TLS uniquement dans le laboratoire isolé. Vérifier RAM, swap et espace physique avant déploiement. Sauvegarder les volumes et respecter les chemins de mise à niveau GitLab avant toute modification du tag/digest.

Tests restants : clone/push SSH et test de restauration.

## 6. Déploiement et enregistrement GitLab Runner

```bash
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab-runner.yml --syntax-check
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab-runner.yml --tags versions
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab-runner.yml --tags job_versions
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab-runner.yml --tags prepare
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab-runner.yml --tags deploy
```

Runner Alpine 19.6.1 et image de job Alpine 3.24.4 : tags et digests explicites dans les variables du groupe. Stack indépendante sous /opt/gitlab-runner. Deuxième déploiement observé : ok=7 changed=0 failed=0 ; actions Compose vides.

Créer un Runner dans GitLab (instance pour le TP, projet recommandé pour limiter le périmètre), avec le tag docker et un timeout de 600 secondes. N'autoriser que des projets de confiance. Récupérer un nouveau token d'authentification sans le partager. Sur le contrôleur :

```bash
mkdir -p secrets
chmod 700 secrets
EDITOR=nano ansible-vault create secrets/gitlab_runner.yml
chmod 600 secrets/gitlab_runner.yml
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab-runner.yml --tags register --ask-vault-pass -e @secrets/gitlab_runner.yml
```

Dans le Vault, définir runner_auth_token avec le token réel. Ne jamais versionner le Vault local, le mot de passe, ni le config.toml généré. L'enregistrement utilise un template TOML et évite de réenregistrer si une section runners existe déjà ; il ne réconcilie pas automatiquement les paramètres de chaque Runner existant. La seconde exécution du tag register reste à valider. no_log protège les sorties Ansible, pas les arguments du processus ni le token stocké sur la cible. Permissions 0600 et HTTP uniquement dans le lab ; HTTPS requis en production.

Le Runner manager monte le socket Docker (accès équivalent à root) mais pas les jobs ; executor Docker non privilégié, concurrence 1, limite par Runner 1, CPU job 1, RAM job 512 Mio, service 0,5 CPU et 256 Mio, un service maximum. Limites configurées mais contrôle cgroups en cours. Les images de job peuvent être remplacées par un pipeline ; le helper est sélectionné par le Runner selon sa version, pas verrouillé par digest dans ce rôle. Isoler les runners de production sur des hôtes dédiés.

## 7. Premier pipeline CI

Copier [le pipeline de test](examples/test-docker-runner/.gitlab-ci.yml) à la racine d'un projet GitLab autorisé à utiliser le Runner. Le commit déclenche les stages test, build et validate. L'image par défaut du Runner est volontairement utilisée. Pipeline #1 Passed ; premier job 22 secondes, aucune attente, image et digest confirmés. Le pipeline d'exemple n'est pas un workflow GitHub Actions et ne réalise pas de déploiement continu.

## 8. Incident mémoire et contrôles restants

Le 30 novembre, l'OOM killer de l'hôte Arch a tué QEMU hébergeant GitLab (environ 8 Gio RSS anonyme). La VM a redémarré et le contrôle HTTP a réussi. Un swap de 8 Gio a été proposé ; son activation n'a pas été attestée par une sortie swapon. Vérifier la mémoire et le swap de l'hôte avant de lancer des jobs. Le swap ne garantit pas l'absence d'OOM.

Restent à confirmer : second enregistrement sans changement, memory.max et cpu.max dans un job, clone/push SSH et restauration. Voir [validation](docs/validation.md).

## Provenance

Projet reconstruit depuis les playbooks et sorties terminal partagés pendant le TP. Les rôles Docker, GitLab et GitLab Runner reprennent les tâches partagées (correctif HTTP inclus) ; `infra.yml`, le Vagrantfile autonome et le script de préparation du contrôleur sont des adaptations de portabilité, non exécutées sur le laboratoire original. Pas de copie directe du système de fichiers de debian1.

## Importer les comptes de la promo depuis un CSV

Après le déploiement de GitLab CE, le playbook `gitlab-users.yml` crée les comptes manquants et accorde le rôle Developer dans le groupe de premier niveau `afpa`. Il crée ce groupe en privé si nécessaire. Pour un autre groupe, ajouter `-e promo_group=nom-du-groupe`. Un groupe existant conserve sa visibilité. Le playbook ne supprime aucun compte, conserve les accès supérieurs et signale les adhésions de niveau inférieur ou temporaires.

Sur l'hôte physique, après mise à jour du dépôt, exécuter `vagrant provision gitlab` avec les deux VM démarrées pour synchroniser les nouveaux fichiers. Sur `debian1`, sous le compte `ansible`, préparer le CSV réel dans le dossier privé du contrôleur. Utiliser des adresses réelles à la place des deux exemples fictifs.

```bash
cd ~/lab-gitlab
install -d -m 700 secrets
cp -n examples/promo.example.csv secrets/promo.csv
chmod 600 secrets/promo.csv
nano secrets/promo.csv
```

Le format est UTF-8 à virgules avec l'en-tête `nom,identifiant,email`. Les champs contenant une virgule doivent être entre guillemets. Le playbook vérifie le CSV et les comptes existants avant la première écriture. Si GitLab refuse une création en cours d'import, corriger la ligne puis relancer.

Créer un jeton personnel administrateur à durée courte, de portée `api`, sur cette instance GitLab. Le saisir dans Bash sur le contrôleur. Le module Ansible contacte l'API sur la boucle locale de la VM `gitlab` via la connexion SSH du lab.

```bash
read -rsp 'Jeton admin GitLab : ' GITLAB_ADMIN_TOKEN && echo
export GITLAB_ADMIN_TOKEN
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab-users.yml --check
ansible-playbook -i inventory/hosts.yml --limit gitlab gitlab-users.yml
unset GITLAB_ADMIN_TOKEN
```

Le mode normal demande à GitLab d'envoyer un lien de définition du mot de passe aux nouveaux comptes. Configurer la messagerie sortante pour ce parcours. **Lab sans SMTP** : ajouter `-e promo_send_email=false` aux commandes. Les comptes sont alors confirmés avec un mot de passe aléatoire non affiché. L'administrateur doit définir un mot de passe individuel et le transmettre en privé avant la première connexion. Garder le vrai CSV hors du dépôt et du montage partagé. Après une reconstruction complète sans restauration, créer un nouveau jeton pour la nouvelle instance.

## Références

- [Vagrant — Ansible provisioner](https://developer.hashicorp.com/vagrant/docs/provisioning/ansible)
- [Docker Engine — Debian](https://docs.docker.com/engine/install/debian/)
- [Ansible — documentation](https://docs.ansible.com/)

