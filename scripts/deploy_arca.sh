#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

if [[ ${1:-} == --help ]]; then
    printf '%s\n' 'Uso: scripts/deploy_arca.sh [base de datos]' \
        'Respalda la base, actualiza DOLAN_l10n_ar_afip y verifica el servicio y la factura 187.'
    exit 0
fi
if (( $# > 1 )); then
    printf '%s\n' 'Uso: scripts/deploy_arca.sh [base de datos]' >&2
    exit 2
fi

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
database=${1:-dolan}
module=addons/DOLAN_l10n_ar_afip
version=$(python3 - "$module/__manifest__.py" <<'PY'
import ast
import sys
from pathlib import Path

print(ast.literal_eval(Path(sys.argv[1]).read_text())['version'])
PY
)
test -s "$module/wizard/afip_invoice_date_views.xml"
test -s "$module/models/fiscal_document_guard.py"
test -s "$module/models/authorized_invoice_lock.py"
docker compose ps odoo db

sql() {
    docker compose exec -T db sh -c '
        database=$1
        shift
        exec psql -X -U "$POSTGRES_USER" -d "$database" -v ON_ERROR_STOP=1 "$@"
    ' sh "$database" "$@"
}

mkdir -p backups
backup="backups/arca-$(date +%Y%m%d-%H%M%S)-$$.dump"
temporary_backup="$backup.partial"
web_stopped=0
cleanup() {
    local status=$?
    if [[ -f "$temporary_backup" ]]; then
        rm -f -- "$temporary_backup"
    fi
    if (( web_stopped )); then
        printf '%s\n' 'Actualización interrumpida. Intentando levantar el servicio web.' >&2
        docker compose up -d --no-deps odoo || true
    fi
    exit "$status"
}
trap cleanup EXIT

docker compose exec -T db sh -c 'exec pg_dump -U "$POSTGRES_USER" -Fc -d "$1"'     sh "$database" > "$temporary_backup"
docker compose exec -T db pg_restore -l < "$temporary_backup" > /dev/null
mv -- "$temporary_backup" "$backup"
printf 'Respaldo verificado: %s\n' "$backup"

docker compose stop odoo
web_stopped=1
docker compose run --rm --no-deps -e ODOO_AUTO_UPDATE=0 odoo \
    -d "$database" -u DOLAN_l10n_ar_afip --stop-after-init --no-http
docker compose up -d --no-deps odoo
web_stopped=0

ready=0
for ((attempt = 1; attempt <= 30; attempt++)); do
    if docker compose exec -T odoo python3 -c \
        'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8069/web/health", timeout=2).close()' \
        > /dev/null 2>&1; then
        ready=1
        break
    fi
    sleep 2
done
if (( ! ready )); then
    docker compose logs --tail=60 odoo >&2
    printf '%s\n' 'Odoo no respondió en el tiempo de verificación.' >&2
    exit 1
fi

installed_version=$(sql -Atc "SELECT latest_version FROM ir_module_module WHERE name = 'DOLAN_l10n_ar_afip' AND state = 'installed'")
if [[ "$installed_version" != "$version" ]]; then
    printf 'Versión instalada: %s. Versión esperada: %s.\n' "$installed_version" "$version" >&2
    exit 1
fi
printf 'Odoo responde. DOLAN_l10n_ar_afip %s instalado.\n' "$installed_version"

sql <<'SQL'
SELECT c.name AS empresa, m.name AS comprobante, m.state AS estado,
       m.invoice_date AS fecha_fiscal,
       COALESCE(m.l10n_ar_afip_auth_code, '') <> '' AS autorizado
FROM account_move AS m
JOIN res_company AS c ON c.id = m.company_id
WHERE m.move_type = 'out_invoice' AND m.name LIKE '%00004-00000187'
  AND c.name ILIKE '%Gorosito%';
SQL
