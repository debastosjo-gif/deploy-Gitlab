#!/usr/bin/env bash
# Depuis debian1, sous le compte ansible, dans le clone séparé Proxmox.
set -euo pipefail
cd "$(dirname "$0")/.."
inv=inventory/proxmox.yml
target=gitlab_proxmox
if [[ "$(id -un)" != ansible ]]; then
    echo "Exécuter sous le compte ansible du contrôleur." >&2
    exit 1
fi

# Refuser un inventaire vide ou une cible différente (Ansible peut sinon ignorer le play).
ansible-inventory -i "$inv" --host "$target" | python3 -c 'import json,sys; v=json.load(sys.stdin); sys.exit(0 if v.get("ansible_host") == "10.2.1.23" else "Cible Proxmox incorrecte")'

# Contrôle de la cible et de ses prérequis, sans installation sur la VM.
ansible-playbook -i "$inv" --limit "$target" proxmox/preflight.yml
ansible-galaxy collection install -r requirements.yml

for playbook in docker.yml gitlab.yml gitlab-runner.yml; do
    ansible-playbook -i "$inv" --limit "$target" "$playbook" --syntax-check
done

# Le rapport doit être examiné avant toute modification de la cible :
# notamment espace libre, ports 8929/2424 et données existantes.
if [[ "${1:-}" != --yes ]]; then
    read -rp "Déployer sur 10.2.1.23 après examen du rapport ? Taper OUI : " confirmation
    [[ "$confirmation" == OUI ]] || { echo "Déploiement annulé."; exit 1; }
fi

ansible-playbook -i "$inv" --limit "$target" docker.yml --tags repository,versions,install
ansible-playbook -i "$inv" --limit "$target" gitlab.yml --tags prepare,deploy,verify
ansible-playbook -i "$inv" --limit "$target" gitlab-runner.yml --tags prepare,deploy
