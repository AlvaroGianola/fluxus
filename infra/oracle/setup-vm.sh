#!/usr/bin/env bash
# Prepara una VM Ubuntu 24.04 (ARM o x86) para Fluxus. Se corre UNA vez, con sudo:
#   sudo bash setup-vm.sh
# Instala Docker, actualizaciones automáticas de seguridad, 2 GB de swap y clona el repo en
# /opt/fluxus. No toca secretos. Ver docs/despliegue.md.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "correlo con sudo" >&2; exit 1; }
usuario="${SUDO_USER:?correlo con sudo desde tu usuario}"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl git age unattended-upgrades

# Docker, del repositorio oficial
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" \
  >/etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
usermod -aG docker "$usuario"

# Actualizaciones de seguridad automáticas
cat >/etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
CONF

# SSH solo con clave, sin root
cat >/etc/ssh/sshd_config.d/10-fluxus.conf <<'CONF'
PasswordAuthentication no
PermitRootLogin no
CONF
sshd -t
systemctl reload ssh

# Swap: margen para picos de memoria
if [[ -z "$(swapon --show)" ]]; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >>/etc/fstab
fi

if [[ ! -d /opt/fluxus ]]; then
  install -d -o "$usuario" -g "$usuario" /opt/fluxus
  sudo -u "$usuario" git clone https://github.com/AlvaroGianola/fluxus.git /opt/fluxus
fi

echo "Listo. Cerrá la sesión y volvé a entrar (para usar docker), y seguí docs/despliegue.md."
echo "Recordá abrir los puertos 80 y 443 en la Security List de Oracle."
