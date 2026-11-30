# Lab GitLab — Infrastructure as Code avec Vagrant et Ansible

> Formation Administrateur DevOps | AFPA | Debian 13 Trixie · KVM/libvirt · Ansible · Docker Engine

**État : infrastructure, Docker Engine et GitLab CE validés dans le TP original ; idempotence des tags install et deploy confirmée.**

## Objectif

Construire un environnement reproductible, modulaire et administrable par Ansible sans intervention manuelle sur le serveur cible. Les paramètres sont séparés de la logique, les versions des cinq paquets Docker sont sélectionnées explicitement et protégées contre les mises à jour non planifiées. Aucun tag `latest` n'est prévu.

## Architecture

```mermaid
flowchart TD
  A[Hôte Arch Linux] --> B[Vagrant + libvirt]
  B --> C[debian1 - contrôleur Ansible]
  B --> D[gitlab - Debian 13]
  A -->|Bootstrap Ansible via Vagrant| D
  C -->|SSH + sudo| D
  D --> E[Docker Engine + Compose]
  E --> F[GitLab CE 19.6.2]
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
├── requirements.yml
├── provisioning/
│   ├── controller.sh
│   ├── bootstrap.yml
│   ├── vars/bootstrap.yml
│   └── files/.gitkeep
├── inventory/
│   ├── hosts.yml
│   ├── group_vars/
│   │   ├── all.yml
│   │   └── gitlab_servers.yml
│   └── host_vars/gitlab.yml
├── roles/
│   ├── docker_engine/
│   │   ├── defaults/main.yml
│   │   ├── tasks/{main,repository,versions,install}.yml
│   │   ├── handlers/main.yml
│   │   └── templates/{docker.sources,daemon.json}.j2
│   └── gitlab/
│       ├── defaults/main.yml
│       ├── tasks/{main,versions,prepare,deploy,verify}.yml
│       └── templates/compose.yml.j2
└── docs/validation.md
```

## Prérequis

Hôte Linux avec virtualisation matérielle, Vagrant, KVM/libvirt, plugin vagrant-libvirt, Ansible, SSH et accès aux dépôts Debian/Docker. Prévoir suffisamment de RAM et d'espace disque. Sur Arch, vérifier `vagrant --version`, `vagrant plugin list`, `ansible --version`, `free -h`, `df -h`.

## 1. Infrastructure et bootstrap

Depuis la racine du dépôt sur l'hôte :

```bash
vagrant validate
vagrant up debian1 --provider=libvirt
vagrant ssh debian1 -c 'sudo cat /home/ansible/.ssh/id_ed25519.pub' > provisioning/files/controller.pub
ssh-keygen -lf provisioning/files/controller.pub
vagrant up gitlab --provider=libvirt
vagrant ssh-config gitlab | awk '$1 == "HostName" {print $2}'
vagrant ssh gitlab -c 'sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub'
```

Le contrôleur génère sa clé localement ; seule la partie publique est transférée. Vagrant utilise son accès initial pour lancer le bootstrap Ansible. La clé privée ne quitte jamais le contrôleur.

Pour un contrôleur existant, ne pas régénérer sa clé : récupérer sa clé publique comme ci-dessus et utiliser son environnement Vagrant existant. Ne pas remplacer le Vagrantfile du laboratoire à cinq VM par celui de cette archive.

## 2. Transférer le projet vers le contrôleur

Depuis l'hôte, toujours à la racine :

```bash
tar -czf /tmp/lab-gitlab-controller.tar.gz ansible.cfg docker.yml gitlab.yml requirements.yml inventory roles docs
vagrant upload /tmp/lab-gitlab-controller.tar.gz /tmp/lab-gitlab-controller.tar.gz debian1
vagrant ssh debian1
sudo -iu ansible
mkdir -p ~/lab-gitlab
tar -xzf /tmp/lab-gitlab-controller.tar.gz -C ~/lab-gitlab
cd ~/lab-gitlab
```

Sur le contrôleur, remplacer la valeur d'exemple par l'adresse découverte à l'étape 1 :

```bash
export GITLAB_IP="ADRESSE_IP_DE_GITLAB"
ssh ansible@"$GITLAB_IP" 'hostname && sudo -n id'
ansible-inventory --graph
ansible gitlab_servers -m ping
ansible gitlab_servers -b -m command -a 'whoami'
```

Vérifier l'empreinte SSH avant de l'accepter. La variable d'environnement doit être définie dans chaque nouvelle session. La vérification des clés d'hôtes reste activée.

## 3. Découvrir les versions et installer Docker

```bash
ansible-playbook docker.yml --syntax-check
ansible-playbook docker.yml --tags repository,versions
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

Les versions sont dans `inventory/group_vars/gitlab_servers.yml`, et non dans les tâches. Si une version n'est plus disponible, sélectionner une nouvelle combinaison explicitement après découverte et simulation.

```bash
ansible-playbook docker.yml --tags install
```

Le rôle vérifie que les versions sont renseignées, simule l'installation APT, installe les paquets exacts, applique le verrouillage, génère `daemon.json` via Jinja2 et active le service. Un handler redémarre Docker si sa configuration change.

## 4. Vérifications et idempotence

```bash
ansible gitlab_servers -b -m command -a 'docker version'
ansible gitlab_servers -b -m command -a 'docker compose version'
ansible gitlab_servers -b -m command -a 'docker buildx version'
ansible gitlab_servers -b -m command -a 'apt-mark showhold'
ansible gitlab_servers -b -m command -a 'cat /etc/docker/daemon.json'
ansible-playbook docker.yml --tags install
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
ansible-playbook gitlab.yml --syntax-check
ansible-playbook gitlab.yml --tags versions
ansible-playbook gitlab.yml --tags prepare
ansible-playbook gitlab.yml --tags deploy
ansible-playbook gitlab.yml --tags verify
```

Image GitLab CE 19.6.2-ce.0 sélectionnée explicitement avec digest SHA256 dans les variables du groupe. La découverte ne modifie pas cette sélection. Le template Compose monte les trois répertoires persistants sous /opt/gitlab, publie HTTP 8929 et SSH Git 2424, et limite les ressources applicatives. Aucun docker run ni latest.

Le contrôle HTTP utilise /users/sign_in : le contrôle initial /-/readiness retournait 404 malgré un conteneur healthy. Le test HTTP 200 et l'écran de configuration administrateur ont été observés. Après correction, `--tags verify` retourne `ok=3 changed=0 failed=0` et `--tags deploy` retourne `ok=9 changed=0 failed=0`, avec `gitlab_deployment.actions: []`. Voir [les preuves de validation](docs/validation.md).

Accès : http://ADRESSE_IP_DE_GITLAB:8929. Compte initial root ; récupérer le mot de passe localement dans /opt/gitlab/config/initial_root_password (sudo), ne jamais le publier, le changer immédiatement. HTTP sans TLS uniquement dans le laboratoire isolé. Vérifier RAM, swap et espace physique avant déploiement. Sauvegarder les volumes et respecter les chemins de mise à niveau GitLab avant toute modification du tag/digest.

Tests restants : clone/push SSH et test de restauration.

## Provenance

Projet reconstruit depuis les playbooks et sorties terminal partagés pendant le TP. Les rôles Docker et GitLab reprennent les tâches partagées (correctif HTTP inclus) ; `infra.yml`, le Vagrantfile autonome et le script de préparation du contrôleur sont des adaptations de portabilité, non exécutées sur le laboratoire original. Pas de copie directe du système de fichiers de debian1.

## Références

- [Vagrant — Ansible provisioner](https://developer.hashicorp.com/vagrant/docs/provisioning/ansible)
- [Docker Engine — Debian](https://docs.docker.com/engine/install/debian/)
- [Ansible — documentation](https://docs.ansible.com/)

