#!/usr/bin/env bash
set -euo pipefail
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y ansible sudo openssh-client
id ansible >/dev/null 2>&1 || useradd -m -s /bin/bash ansible
install -d -m 700 -o ansible -g ansible /home/ansible/.ssh
if [ ! -f /home/ansible/.ssh/id_ed25519 ]; then
  sudo -u ansible ssh-keygen -q -t ed25519 -N '' -f /home/ansible/.ssh/id_ed25519
fi
