# GitLab sur Proxmox — procédure isolée

Contrôleur : compte `ansible` sur `debian1`. Cibles Debian 13 Trixie : `gitlab_proxmox` (`10.2.1.23/24`) et `gitlab_runner1` (`10.2.1.24/24`). Les inventaires utilisent l'adresse sans préfixe.

| Groupe Ansible | Hôte | Fonction |
|---|---|---|
| `gitlab_servers` | `gitlab_proxmox` | GitLab CE et import des comptes |
| `gitlab_runners` | `gitlab_runner1` | Runner Docker dédié |
| `docker_hosts` | Les deux | Docker Engine, toujours limiter à la cible souhaitée |

Le Runner se connecte à `http://10.2.1.23:8929`, pas à sa propre IP. Le lab Vagrant conserve une seule VM pour les deux fonctions. Aucune migration ni suppression de conteneur existant n'est effectuée automatiquement.

**Ne jamais lancer `vagrant provision gitlab`, `vagrant up --provision` ou un playbook avec l'inventaire du laboratoire local pour déployer Proxmox.** Le GitLab Vagrant est une autre VM. L'inventaire par défaut de cette branche est volontairement vide. Choisir explicitement l'inventaire et la limite dans chaque commande. Ne pas réutiliser les secrets ou les données du GitLab local.

## 1. Prérequis

Sur la cible : SSH actif et Python 3, adresse statique et passerelle valides, DNS joignables depuis le réseau du site, horloge UTC correcte (NTP fonctionnel recommandé), accès aux dépôts Debian et Docker et à Docker Hub. Vérifier les ports 8929 (HTTP) et 2424 (Git SSH), l'espace disponible et les ressources (référence : 8 Gio de RAM, 4 vCPU, disque 100 Gio ; prévoir le stockage et les sauvegardes nécessaires selon l'usage).

Depuis la console ou une session SSH de la cible :

```bash
ip -br addr
ip route
cat /etc/resolv.conf
getent ahostsv4 deb.debian.org
getent ahostsv4 download.docker.com
getent ahostsv4 registry-1.docker.io
date -u
timedatectl status
```

Utiliser les DNS autorisés du réseau. Si les DNS publics sont filtrés, utiliser les résolveurs internes fournis par l'administrateur du réseau. Rendre la correction persistante dans le gestionnaire réseau effectif (sur la VM testée, IP statique dans `/etc/network/interfaces`, et `resolv.conf` généré ; vérifier la persistance avant de redémarrer). Ne pas redémarrer le réseau à distance sans accès console.

Si APT échoue avec `Signature ... was created after the --not-after date`, comparer l'heure UTC de la VM à une source fiable, corriger la synchronisation, puis relancer APT. Ne pas contourner les signatures ni la validation TLS.

## 2. Récupérer la branche sur le contrôleur existant

Depuis l'hôte physique, dans le répertoire Vagrant existant :

```bash
vagrant ssh debian1
```

Si Git manque sur debian1, l'installer depuis le compte administrateur **de debian1** (pas sur le GitLab local) : `sudo apt install git`. Puis :

```bash
sudo -iu ansible
cd ~
git clone --single-branch --branch feature/gitlab-proxmox https://github.com/debastosjo-gif/deploy-Gitlab.git ~/lab-gitlab-proxmox
cd ~/lab-gitlab-proxmox
git rev-parse --short HEAD
ansible --version
ansible-inventory -i inventory/proxmox.yml --graph
ip route get 10.2.1.23
```

Si ce clone séparé existe déjà, utiliser `cd ~/lab-gitlab-proxmox && git pull --ff-only` à la place du clone. Ne pas réécrire le projet local `~/lab-gitlab`. Le graphe doit contenir uniquement `gitlab_proxmox` dans `gitlab_servers` et `gitlab_runner1` dans `gitlab_runners`, tous deux sous `docker_hosts`. Vérifier que le fichier de configuration Ansible est celui de ce clone. La présence d'une route ne garantit pas la connexion SSH.

## 3. Bootstrap du serveur GitLab CE (si le compte ansible n'existe pas)

Sur la cible, utiliser le compte administrateur existant. Si SSH root est bloqué (cas du TP), **ne pas activer SSH root**. Utiliser un compte humain d'administration ayant sudo ; sur la VM du TP c'était un compte local appelé `gitlab`. Ne pas donner sudo à un compte de service. Si besoin, depuis une console root, installer sudo et ajouter le compte d'administration au groupe sudo, puis ouvrir une nouvelle session et vérifier `sudo whoami`.

Depuis debian1, sous le compte ansible, utiliser le compte initial :

```bash
read -rp 'Compte SSH initial de la VM : ' ADMIN_VM
ssh "$ADMIN_VM@10.2.1.23" 'hostname; cat /etc/os-release'
```

À la première connexion, vérifier l'empreinte de la clé d'hôte auprès de la console Proxmox (Ed25519 : `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`). La clé privée du contrôleur reste sur debian1. Le bootstrap nécessite sa clé publique `~/.ssh/id_ed25519.pub`.

Cas du compte initial avec mot de passe SSH et sudo :

```bash
ansible-playbook -i inventory/proxmox.yml --limit gitlab_proxmox proxmox/bootstrap.yml -e "ansible_user=$ADMIN_VM" --ask-pass --ask-become-pass
```

En cas d'authentification initiale par clé, retirer `--ask-pass`. Si le compte initial est root déjà autorisé en SSH ou a sudo sans mot de passe, retirer `--ask-become-pass`. Si une autre clé est nécessaire au premier accès, passer son chemin via `-e ansible_ssh_private_key_file=/chemin/cle`. Le bootstrap installe sudo si nécessaire, crée le compte ansible et autorise sa clé et son sudo NOPASSWD (lab isolé uniquement).

Valider sans mot de passe :

```bash
ansible -i inventory/proxmox.yml gitlab_proxmox -m ping
ansible -i inventory/proxmox.yml gitlab_proxmox -b -m command -a 'id -u'
```

Attendu : `pong` et UID `0`. Examiner ensuite le rapport en lecture seule :

```bash
ansible-playbook -i inventory/proxmox.yml --limit gitlab_proxmox proxmox/preflight.yml
```

Vérifier l'identité, les ressources, la date, l'espace disque, les ports, les répertoires déjà présents. Si des services ou données existent, ne pas les écraser : identifier leur origine et préparer une sauvegarde avant toute intervention. Le rapport n'est pas un test de disponibilité de tous les ports, paquets et images.

## 4. Déploiement recommandé, par étapes

Sous `ansible@debian1`, dans le clone séparé :

```bash
ansible-playbook -i inventory/proxmox.yml --limit gitlab_proxmox docker.yml --syntax-check
ansible-playbook -i inventory/proxmox.yml --limit gitlab_proxmox docker.yml --tags repository,versions
```

Le second playbook configure APT et affiche les versions ; il n'installe pas Docker Engine. Vérifier les versions épinglées dans `inventory/group_vars/docker_hosts.yml`. Si l'une est indisponible, arrêter et choisir explicitement une combinaison compatible. Ne pas remplacer par latest.

```bash
ansible-playbook -i inventory/proxmox.yml --limit gitlab_proxmox docker.yml --tags install
ansible -i inventory/proxmox.yml gitlab_proxmox -b -m shell -a 'docker version; docker compose version; docker buildx version; apt-mark showhold; systemctl is-active docker'
```

Installer la collection sur le contrôleur, puis vérifier et déployer GitLab :

```bash
ansible-galaxy collection install -r requirements.yml
ansible-playbook -i inventory/proxmox.yml --limit gitlab_proxmox gitlab.yml --syntax-check
ansible-playbook -i inventory/proxmox.yml --limit gitlab_proxmox gitlab.yml --tags prepare
ansible-playbook -i inventory/proxmox.yml --limit gitlab_proxmox gitlab.yml --tags deploy
curl -I http://10.2.1.23:8929/users/sign_in
```

La phase prepare génère et valide Compose ; deploy démarre GitLab et attend la page de connexion. Le premier démarrage peut prendre plusieurs minutes. Les digests épinglés doivent rester disponibles. Vérifier le conteneur et ses journaux si le contrôle HTTP échoue. Accéder à http://10.2.1.23:8929 ; compte initial root, mot de passe initial à récupérer localement sur la VM dans `/opt/gitlab/config/initial_root_password` sans le partager, puis le changer.

Alternative automatisée pour le serveur CE uniquement : `bash proxmox/deployer.sh`. Le script vérifie la cible, affiche le rapport de précontrôle, installe la collection, vérifie la syntaxe, puis demande une confirmation avant déploiement. L'option `--yes` est réservée à une exécution non interactive après examen explicite du rapport. En cas de reprise partielle, préférer les étapes ci-dessus.

## 5. Déployer un Runner dédié (10.2.1.24)

Ne pas relancer le déploiement de GitLab CE pour ajouter un Runner. Si un Runner avait déjà été installé sur le serveur CE, ne pas le supprimer ni le désenregistrer automatiquement : examiner son état et planifier sa migration séparément.

Sur la VM Runner, préparer IP fixe, route, DNS, horloge, Python 3, SSH et sudo. Sur debian1, dans le clone séparé, vérifier le réseau depuis le compte ansible :

```bash
ip route get 10.2.1.24
ssh git-runner1@10.2.1.24 'hostname; cat /etc/os-release'
```

Vérifier l'empreinte SSH avec la console du Runner avant de l'accepter. Le compte administratif initial du TP est `git-runner1` avec sudo (test `sudo whoami` → root). Bootstrap :

```bash
ansible-playbook -i inventory/proxmox.yml --limit gitlab_runner1 proxmox/runner-bootstrap.yml -e ansible_user=git-runner1 --ask-pass --ask-become-pass
ansible -i inventory/proxmox.yml gitlab_runner1 -m ping
ansible -i inventory/proxmox.yml gitlab_runner1 -b -m command -a 'id -u'
ansible-playbook -i inventory/proxmox.yml --limit gitlab_runner1 proxmox/runner-preflight.yml
```

Le bootstrap et le précontrôle imposent un seul Runner dédié ; le hostname doit correspondre à l'alias Ansible après remplacement des underscores par des tirets, sans distinction de casse (ex. `gitlab_runner1` → `Gitlab-runner1`). Examiner les ressources, le stockage, l'heure, les ports et les données existantes. Dimensionner le Runner selon la charge des pipelines.

Installer Docker exclusivement sur le Runner :

```bash
ansible-playbook -i inventory/proxmox.yml --limit gitlab_runner1 docker.yml --syntax-check
ansible-playbook -i inventory/proxmox.yml --limit gitlab_runner1 docker.yml --list-hosts
ansible-playbook -i inventory/proxmox.yml --limit gitlab_runner1 docker.yml --tags repository,versions
ansible-playbook -i inventory/proxmox.yml --limit gitlab_runner1 docker.yml --tags install
ansible -i inventory/proxmox.yml gitlab_runner1 -b -m shell -a 'docker version; docker compose version; docker buildx version; apt-mark showhold; systemctl is-active docker'
```

Vérifier l'accès au serveur CE depuis le Runner (HTTP 200 attendu) et déployer :

```bash
ansible -i inventory/proxmox.yml gitlab_runner1 -m ansible.builtin.uri -a 'url=http://10.2.1.23:8929/users/sign_in status_code=200'
ansible-galaxy collection install -r requirements.yml
ansible-playbook -i inventory/proxmox.yml --limit gitlab_runner1 gitlab-runner.yml --syntax-check
ansible-playbook -i inventory/proxmox.yml --limit gitlab_runner1 gitlab-runner.yml --list-hosts
ansible-playbook -i inventory/proxmox.yml --limit gitlab_runner1 gitlab-runner.yml --tags prepare,deploy
```

Le Runner doit être enregistré ensuite ; le conteneur seul ne suffit pas pour exécuter des jobs CI. Pour ajouter un autre Runner, déclarer un hôte unique sous `gitlab_runners.hosts` avec son IP, sa description et les options SSH ; suivre la même procédure avec son alias, son compte initial et son propre jeton. L'URL du serveur GitLab est héritée du groupe.

## 6. Enregistrer le Runner et importer les comptes

Créer le Runner avec le tag `docker` dans cette nouvelle instance GitLab. Dans un Vault dédié à ce Runner, définir `runner_auth_token` avec son jeton `glrt-…`.

```bash
install -d -m 700 secrets
ansible-vault create secrets/runner1-proxmox.yml
ansible-playbook -i inventory/proxmox.yml --limit gitlab_runner1 gitlab-runner.yml --tags register --ask-vault-pass -e @secrets/runner-proxmox.yml
```

Pour la promotion, préparer `secrets/promo.csv` et exporter le jeton administrateur de **cette instance** selon la [procédure CSV](../README.md#importer-les-comptes-de-la-promo-depuis-un-csv), sans utiliser ses commandes Vagrant. Sans SMTP, ajouter `-e promo_send_email=false` aux commandes suivantes.

```bash
ansible-playbook -i inventory/proxmox.yml --limit gitlab_proxmox gitlab-users.yml --check
ansible-playbook -i inventory/proxmox.yml --limit gitlab_proxmox gitlab-users.yml
unset GITLAB_ADMIN_TOKEN
```

Ne pas versionner les vrais CSV, jetons, clés privées ni mots de passe. HTTP sans TLS est réservé à un lab isolé.

Voir [le retour d'expérience](../docs/validation.md#validation-proxmox--16-décembre-2026) pour les étapes effectivement observées.
