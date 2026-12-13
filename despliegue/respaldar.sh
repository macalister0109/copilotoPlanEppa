#!/usr/bin/env bash
# Respaldo de la BD del Copiloto EPPA. Úsalo SIEMPRE antes de migrar.
#
#   ./despliegue/respaldar.sh            # deja ~/respaldos/copiloto-AAAA-MM-DD_HHMM.sql.gz
#
# La clave root se lee dentro del contenedor: no pasa por la línea de comandos del servidor.
set -euo pipefail
cd "$(dirname "$0")/.."

DESTINO="${RESPALDOS:-$HOME/respaldos}"
mkdir -p "$DESTINO"
chmod 700 "$DESTINO"
ARCHIVO="$DESTINO/copiloto-$(date +%F_%H%M).sql.gz"

docker compose -f docker-compose.prod.yml exec -T bd sh -c \
  'mariadb-dump -u root -p"$MARIADB_ROOT_PASSWORD" --single-transaction --routines "$MARIADB_DATABASE"' \
  | gzip > "$ARCHIVO"

# Un respaldo vacío es peor que ninguno: avisar.
if [ "$(gzip -dc "$ARCHIVO" | head -c 100 | wc -c)" -lt 100 ]; then
  echo "ERROR: el respaldo salió vacío ($ARCHIVO)" >&2
  exit 1
fi
chmod 600 "$ARCHIVO"
echo "Respaldo listo: $ARCHIVO"
