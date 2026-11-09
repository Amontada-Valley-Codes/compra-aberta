#!/usr/bin/env bash
set -euo pipefail

SITE="/etc/nginx/sites-available/comprasabertas-app"
SNIPPET="/etc/nginx/snippets/compra-aberta-data.conf"

if [[ ! -f "$SITE" ]]; then
  echo "Nginx site file not found: $SITE" >&2
  exit 1
fi

if [[ ! -f "$SNIPPET" ]]; then
  echo "Compra Aberta API Nginx snippet not found: $SNIPPET" >&2
  exit 1
fi

python3 - "$SITE" <<'PY'
from datetime import datetime
from pathlib import Path
import os
import shutil
import sys
import tempfile

site = Path(sys.argv[1])
content = site.read_text(encoding="utf-8")
include = "    include /etc/nginx/snippets/compra-aberta-data.conf;"

if include in content:
    raise SystemExit(0)

anchor = "    location / {"
if content.count(anchor) != 1:
    raise SystemExit(
        f"Expected exactly one root location in {site}; refusing to patch it."
    )

backup = site.with_name(
    f"{site.name}.bak-{datetime.now().strftime('%Y%m%d%H%M%S')}"
)
shutil.copy2(site, backup)
updated = content.replace(anchor, f"{include}\n\n{anchor}", 1)
fd, temporary_name = tempfile.mkstemp(prefix=f".{site.name}.", dir=site.parent)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as temporary:
        temporary.write(updated)
    os.chmod(temporary_name, site.stat().st_mode & 0o777)
    os.replace(temporary_name, site)
except Exception:
    try:
        os.unlink(temporary_name)
    except FileNotFoundError:
        pass
    raise

print(f"Restored API route in {site}; backup: {backup}")
PY

/usr/sbin/nginx -t
/usr/sbin/nginx -g 'daemon on; master_process on;' -s reload
