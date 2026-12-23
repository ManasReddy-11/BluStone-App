#!/usr/bin/env bash
# Prepares a fresh Ubuntu 24.04 server. Run it as root, once. Running it again is safe.
set -euo pipefail
[[ $EUID == 0 ]] || { echo "Run this with sudo." >&2; exit 1; }
. /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]] || { echo "This script expects Ubuntu 24.04." >&2; exit 1; }
HERE=$(dirname "$(readlink -f "$0")")
export DEBIAN_FRONTEND=noninteractive

echo "Installing updates, Docker and the firewall. This takes a few minutes."
apt-get update -qq
apt-get -y -qq --with-new-pkgs upgrade >/dev/null
apt-get install -y -qq docker.io docker-compose-v2 docker-buildx openssl curl rclone ufw unattended-upgrades >/dev/null
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
CONF
# Kernel fixes only work after a restart. Do it at 03:00 in India, and only when one is waiting.
cat > /etc/apt/apt.conf.d/52hirelocal <<'CONF'
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "03:00";
CONF
timedatectl set-timezone Asia/Kolkata
if [[ ! -e /etc/docker/daemon.json ]]; then
  # Apps keep running while Docker itself is updated. Small networks leave room for many companies.
  echo '{"live-restore": true, "default-address-pools": [{"base": "10.201.0.0/16", "size": 24}]}' > /etc/docker/daemon.json
  systemctl restart docker
fi
systemctl enable --now docker >/dev/null 2>&1

# Only sign-in, web and secure web are reachable from outside.
ufw allow OpenSSH >/dev/null 2>&1 || ufw allow 22/tcp >/dev/null
ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; ufw allow 443/udp >/dev/null
ufw --force enable >/dev/null

# A little swap keeps a small server alive through short peaks.
if [[ -z $(swapon --show --noheadings) && ! -e /swapfile ]]; then
  if fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile; then
    echo "/swapfile none swap sw 0 0" >> /etc/fstab
  else
    rm -f /swapfile; echo "Continuing without swap."
  fi
fi

ln -sf "$HERE/hirelocal" /usr/local/bin/hirelocal
cat > /etc/systemd/system/hirelocal-nightly.service <<'UNIT'
[Unit]
Description=HireLocal upkeep and backups
After=docker.service network-online.target
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/local/bin/hirelocal nightly
UNIT
cat > /etc/systemd/system/hirelocal-nightly.timer <<'UNIT'
[Unit]
Description=Every midnight in India, or as soon as the server is back
[Timer]
OnCalendar=*-*-* 00:00:00
Persistent=true
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now hirelocal-nightly.timer >/dev/null 2>&1
hirelocal init

cat <<'DONE'

The server is ready.

1. Copy the backup key below into your password manager now. Backups cannot be opened without it.
DONE
cat /etc/hirelocal/backup.key
cat <<'DONE'

2. Point an address at this server, then add your first company:
   sudo hirelocal add sunrise sunrise.example.com owner@example.com "Sunrise Homes"
DONE
[[ ! -f /var/run/reboot-required ]] || printf '\nFirst restart once, so the latest security fixes take effect: sudo reboot\n'
