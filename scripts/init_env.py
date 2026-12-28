"""Create a local configuration once. Never display credentials."""
import os
from pathlib import Path
import secrets

root = Path(__file__).resolve().parents[1]
template = (root / ".env.example").read_text()
for key in ("MARIADB_ROOT_PASSWORD", "FRAPPE_ADMIN_PASSWORD", "DJANGO_SECRET_KEY", "DB_PASSWORD"):
    template = template.replace(f"{key}=\n", f"{key}={secrets.token_hex(32)}\n")
try:
    fd = os.open(root / ".env", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
except FileExistsError:
    raise SystemExit("Existing .env preserved. Check it privately against .env.example.")
with os.fdopen(fd, "w") as config:
    config.write(template)
