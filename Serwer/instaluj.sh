#!/bin/sh
# Instaluje albo aktualizuje API rekordów jako usługę systemd. Uruchom na serwerze jako root: sh instaluj.sh
# Nie rusza nginx: robi to nginx_wpis.py. Bazy z wynikami nie kasuje.
set -eu
[ "$(id -u)" = 0 ] || { echo "Zaloguj się jako root."; exit 1; }
command -v python3 >/dev/null || { echo "Brakuje python3."; exit 1; }
python3 -c 'import sys, sqlite3; sys.exit(sys.version_info < (3, 8))' || { echo "Potrzebny jest Python 3.8 lub nowszy."; exit 1; }
cd "$(dirname "$0")"
PORT="${PORT:-8790}"
install -D -m 755 rekordy.py /opt/sanki90-rekordy/rekordy.py
cat > /etc/systemd/system/sanki90-rekordy.service <<KONIEC
[Unit]
Description=Rekordy gry Sanki 90
After=network.target

[Service]
ExecStart=/usr/bin/env python3 -I /opt/sanki90-rekordy/rekordy.py serwer --port $PORT
Environment=REKORDY_DANE=/var/lib/sanki90-rekordy
StateDirectory=sanki90-rekordy
StateDirectoryMode=0700
DynamicUser=yes
Restart=on-failure
RestartSec=3
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
MemoryMax=128M

[Install]
WantedBy=multi-user.target
KONIEC
systemctl daemon-reload
systemctl enable sanki90-rekordy >/dev/null 2>&1
systemctl restart sanki90-rekordy
i=0
until python3 -c "import urllib.request as u; print('Usługa działa:', u.urlopen('http://127.0.0.1:$PORT/rekordy', timeout=3).read().decode())" 2>/dev/null; do
  i=$((i + 1)); [ $i -lt 10 ] || { echo "Usługa nie odpowiada:"; journalctl -u sanki90-rekordy -n 20 --no-pager; exit 1; }
  sleep 1
done
cat <<KONIEC

Uruchom: python3 nginx_wpis.py twoja-domena.pl. Albo dodaj sam w bloku server { } swojej strony, który ma "listen 443":

    location ^~ /sanki90/api/ {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header X-Real-IP \$remote_addr;
        client_max_body_size 2k;
    }

Potem: nginx -t && systemctl reload nginx
KONIEC
