#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 server for Adrian (run with sudo).
#
# Big picture: installs Docker, adds swap so the web build and scans can't run out of memory, and
# adds a firewall rule so no container can reach the cloud's metadata service (which
# hands out the VM's credentials). Scans already refuse private addresses in code
# (ADR-0010); this rule is the second lock at the operating-system level (Codex M7 review).
# Safe to run twice.
set -euo pipefail

# 1. Docker Engine and the Compose plugin, from Docker's official script.
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi
usermod -aG docker "${SUDO_USER:-$USER}"

# 2. A 4 GB swap file: the free-tier VM has 1 GB of memory. Building the web app and a
#    scan's Chromium both need more than that at their peak; swap lets them finish.
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 4G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi

# 3. Containers may not talk to the metadata service (169.254.169.254). DOCKER-USER is the
#    chain Docker leaves for our own rules; a systemd unit re-adds the rule after reboots.
cat > /etc/systemd/system/adrian-block-metadata.service <<'UNIT'
[Unit]
Description=Block containers from the cloud metadata service (Adrian)
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
ExecStart=/bin/sh -c 'iptables -C DOCKER-USER -d 169.254.169.254 -j DROP 2>/dev/null || iptables -I DOCKER-USER -d 169.254.169.254 -j DROP'
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now adrian-block-metadata.service

echo "Done. Log out and back in so your user can run docker without sudo."
