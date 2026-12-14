#!/usr/bin/env bash
# Despliegue del gestor de recursos como demonio de systemd (Ubuntu).
# Uso:  sudo bash scripts/setup.sh [--firewall]
#   GESTOR_TOKEN=clave sudo ... para elegir el token (si no, se genera uno al azar).
set -e
[ "$(id -u)" -eq 0 ] || { echo "Ejecuta con sudo"; exit 1; }

RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${DEST:-/opt/gestor-recursos}"
ENVF="${ENVF:-/etc/gestor-recursos.env}"
UNIT="${UNIT:-/etc/systemd/system/gestor-recursos.service}"

echo "1/5 Copiando el codigo a $DEST"
mkdir -p "$DEST"
cp "$RAIZ/src/gestor.py" "$RAIZ/src/api.py" "$DEST/"

echo "2/5 Entorno de Python (FastAPI + uvicorn)"
if [ ! -x "$DEST/venv/bin/uvicorn" ]; then
  rm -rf "$DEST/venv"
  python3 -m venv "$DEST/venv" 2>/dev/null || {
    rm -rf "$DEST/venv"
    python3 -m venv --without-pip "$DEST/venv"
    curl -sS https://bootstrap.pypa.io/get-pip.py | "$DEST/venv/bin/python"
  }
  "$DEST/venv/bin/pip" install -q fastapi uvicorn
fi

echo "3/5 Configuracion en $ENVF"
if [ ! -f "$ENVF" ]; then
  TOKEN="${GESTOR_TOKEN:-$(head -c 32 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 24)}"
  printf 'GESTOR_TOKEN=%s\nGESTOR_ORIGENES=http://localhost:3005,http://localhost:4321\n' "$TOKEN" > "$ENVF"
  chmod 600 "$ENVF"
fi

echo "4/5 Instalando y arrancando el servicio de systemd"
cp "$RAIZ/systemd/gestor-recursos.service" "$UNIT"
systemctl daemon-reload
systemctl enable gestor-recursos.service
systemctl restart gestor-recursos.service

echo "5/5 Firewall"
if [ "$1" = "--firewall" ]; then
  ufw allow 22/tcp
  ufw allow 80/tcp
  ufw allow 443/tcp
  ufw allow 3005/tcp
  ufw allow 8000:8499/tcp
  ufw default deny incoming
  ufw --force enable
else
  echo "   (omitido; usa --firewall para activar ufw)"
fi

sleep 2
systemctl --no-pager --lines=0 status gestor-recursos.service || true
echo; echo "Listo. El token esta en $ENVF"
