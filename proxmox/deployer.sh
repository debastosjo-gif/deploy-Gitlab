#!/usr/bin/env bash
# Depuis debian1, sous le compte ansible, avec le dépôt dans ~/lab-gitlab.
set -euo pipefail
cd "$(dirname "$0")/.."
inv=inventory/proxmox.yml
ansible -i "$inv" gitlab_proxmox -b -m ansible.builtin.command -a 'id -u'
ansible-galaxy collection install -r requirements.yml
ansible-playbook -i "$inv" --limit gitlab_proxmox docker.yml --tags repository,versions,install
ansible-playbook -i "$inv" --limit gitlab_proxmox gitlab.yml --tags prepare,deploy,verify
ansible-playbook -i "$inv" --limit gitlab_proxmox gitlab-runner.yml --tags prepare,deploy
