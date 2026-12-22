#!/bin/bash
# 起動のたびに動く（Compute Engine の startup-script）。何度動いても同じ結果になるように書く
set -euo pipefail
MD=http://metadata.google.internal/computeMetadata/v1/instance
md() { curl -sSf -H "Metadata-Flavor: Google" "$MD/$1"; }

if ! python3 -c "import psycopg2" 2>/dev/null; then
  apt-get update -y
  apt-get install -y python3-psycopg2
fi

useradd --system --home-dir /var/lib/shop --no-create-home shop 2>/dev/null || true
install -d -m 755 /opt/shop
md attributes/app-py > /opt/shop/app.py
md attributes/db-ca > /opt/shop/db-ca.pem

PW=$(gcloud secrets versions access latest --secret="$(md attributes/db-secret)")
umask 077
cat > /etc/shop.env <<ENV
DB_HOST=$(md attributes/db-host)
DB_NAME=shop
DB_USER=shopapp
DB_PASSWORD=$PW
DB_SSLMODE=verify-ca
DB_SSLROOTCERT=/opt/shop/db-ca.pem
INSTANCE_NAME=$(md name)
ZONE=$(md zone | awk -F/ '{print $NF}')
ENV
umask 022

cat > /etc/systemd/system/shop.service <<'UNIT'
[Unit]
Description=Maruyama net super order API
After=network-online.target
Wants=network-online.target

[Service]
User=shop
StateDirectory=shop
EnvironmentFile=/etc/shop.env
ExecStart=/usr/bin/python3 /opt/shop/app.py
Restart=always
RestartSec=3
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable shop
systemctl restart shop
