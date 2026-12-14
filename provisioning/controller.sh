#!/usr/bin/env bash
# Provisionnement Vagrant de debian1 (Debian 13, shell privilégié).
set -Eeuo pipefail
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
trap 'echo "Échec du provisionnement à la ligne $LINENO" >&2' ERR

if (( EUID != 0 )); then
    echo "Exécuter ce script en root sur debian1." >&2
    exit 1
fi

apt-get update
apt-get install -y ansible sudo openssh-client locales
if ! locale -a | grep -ix 'fr_FR.utf8' >/dev/null; then
    sed -i -E 's/^# *fr_FR.UTF-8 +UTF-8$/fr_FR.UTF-8 UTF-8/' /etc/locale.gen
    grep -qxF 'fr_FR.UTF-8 UTF-8' /etc/locale.gen ||
        echo 'fr_FR.UTF-8 UTF-8' >> /etc/locale.gen
    locale-gen
fi

if ! id ansible >/dev/null 2>&1; then
    useradd --create-home --user-group --shell /bin/bash ansible
fi
home=$(getent passwd ansible | cut -d: -f6)
[[ -n "$home" && "$home" != / && -d "$home" ]]

# Toutes les opérations sur les clés se font sous le compte qui lancera Ansible.
sudo -Hu ansible bash -se <<'KEYS'
set -eu
umask 077
cd "$HOME"
mkdir -p .ssh
chmod 700 .ssh
key=.ssh/id_ed25519
if [[ ! -e "$key" ]]; then
    ssh-keygen -q -t ed25519 -N '' -C ansible@debian1 -f "$key"
fi
chmod 600 "$key"
# Reconstituer la partie publique même si le .pub a disparu.
public=$(ssh-keygen -y -P '' -f "$key")
[[ "$public" == "ssh-ed25519 "* ]]
printf '%s\n' "$public" > "$key.pub"
chmod 644 "$key.pub"
ssh-keygen -lf "$key.pub"
KEYS
