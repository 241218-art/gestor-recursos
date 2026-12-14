#!/usr/bin/env bash
# Agrega el panel "Recursos" a una COPIA de la interfaz de G5 (no toca el original).
# Uso:  bash integrar.sh /ruta/a/la/copia-de-radio-epiis
set -e
G5="${1:?Falta la ruta de la copia de la interfaz de G5}"
AQUI="$(cd "$(dirname "$0")" && pwd)"
[ -f "$G5/src/components/Navbar.astro" ] || { echo "No parece la interfaz de G5: $G5"; exit 1; }

echo "1/3 Pagina del panel"
cp "$AQUI/recursos.astro" "$G5/src/pages/recursos.astro"

echo "2/3 Puente hacia la API del gestor (el token queda en el servidor)"
mkdir -p "$G5/src/pages/api/recursos"
cp "$AQUI/[...ruta].ts" "$G5/src/pages/api/recursos/[...ruta].ts"

echo "3/3 Boton Recursos en la barra superior"
if grep -q '/recursos' "$G5/src/components/Navbar.astro"; then
  echo "   (el boton ya estaba)"
else
  (cd "$G5" && patch -p1 < "$AQUI/Navbar.patch")
fi

echo "Listo. Agrega al .env de la interfaz:"
echo "  GESTOR_URL=http://127.0.0.1:8600"
echo "  GESTOR_TOKEN=<el token de /etc/gestor-recursos.env>"
echo "  GESTOR_UNIDADES=azuracast,mysql-radio"
