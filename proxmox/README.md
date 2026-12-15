# Déployer GitLab sur la VM Proxmox

Le contrôleur est le compte `ansible` sur `debian1`. La cible est la VM Debian 13 Trixie `gitlab_proxmox`, configurée en `10.2.1.23/24`. Le préfixe réseau reste dans la configuration de la VM. L'inventaire Ansible utilise l'adresse seule. Prévoir Python 3, SSH, une route depuis le contrôleur et un compte initial disposant de sudo ou un accès SSH root déjà configuré.

## Récupérer la branche

Depuis le clone sur l'hôte physique, si les deux VM Vagrant du lab tournent :

```bash
git fetch origin
git switch feature/gitlab-proxmox
git pull --ff-only
vagrant provision gitlab
vagrant ssh debian1
sudo -iu ansible
cd ~/lab-gitlab
```

La commande Vagrant rejoue le bootstrap du lab existant et synchronise ses sources vers debian1. Si seule debian1 tourne, on peut aussi cloner la branche directement sous son compte ansible puis travailler dans ce clone :

```bash
git clone --branch feature/gitlab-proxmox https://github.com/debastosjo-gif/deploy-Gitlab.git ~/lab-gitlab-proxmox
cd ~/lab-gitlab-proxmox
```

## Préparer le premier accès

Sur debian1, dans le projet :

```bash
ansible-inventory -i inventory/proxmox.yml --graph
ip route get 10.2.1.23
read -rp 'Compte SSH initial de la VM : ' ADMIN_VM
ssh -i ~/.ssh/id_ed25519 "$ADMIN_VM@10.2.1.23" 'hostname; cat /etc/os-release'
```

À la première connexion, comparer l'empreinte affichée à celle de la clé d'hôte correspondante dans la console Proxmox (pour Ed25519 : `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`). Si le compte initial utilise une autre clé, indiquer son chemin avec `-i` dans SSH et `-e ansible_ssh_private_key_file=/chemin/cle` dans le bootstrap.

```bash
ansible-playbook -i inventory/proxmox.yml proxmox/bootstrap.yml -e "ansible_user=$ADMIN_VM" --ask-pass --ask-become-pass
```

Avec une authentification par clé, retirer `--ask-pass`. Pour root ou sudo sans mot de passe, retirer `--ask-become-pass`. Le rôle d'administration du lab utilise le compte distant ansible avec sudo sans mot de passe. Sa clé privée reste dans debian1.

## Déployer et vérifier

```bash
bash proxmox/deployer.sh
ssh ansible@10.2.1.23 "sudo grep '^Password:' /opt/gitlab/config/initial_root_password"
```

Le script contrôle SSH et sudo, installe la collection du dépôt puis déploie Docker, GitLab CE et GitLab Runner. Ouvrir http://10.2.1.23:8929 depuis le réseau du lab. Le compte initial est root. Le déploiement reprend les versions épinglées du projet et suppose qu'elles sont encore disponibles.

## Enregistrer le Runner et importer les comptes

Créer le Runner avec le tag `docker` dans cette nouvelle instance GitLab. Dans un Vault dédié à cette cible, définir `runner_auth_token` avec son jeton `glrt-…`.

```bash
install -d -m 700 secrets
ansible-vault create secrets/runner-proxmox.yml
ansible-playbook -i inventory/proxmox.yml gitlab-runner.yml --tags register --ask-vault-pass -e @secrets/runner-proxmox.yml
```

Pour la promotion, préparer `secrets/promo.csv` et exporter le jeton administrateur de **cette instance** selon la [procédure CSV](../README.md#importer-les-comptes-de-la-promo-depuis-un-csv). Pour un lab sans SMTP, appliquer l'option décrite dans cette procédure.

```bash
ansible-playbook -i inventory/proxmox.yml gitlab-users.yml --check
ansible-playbook -i inventory/proxmox.yml gitlab-users.yml
unset GITLAB_ADMIN_TOKEN
```
