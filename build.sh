#!/usr/bin/env bash
# build.sh — Render build script for IntelliConsult (ICMP)
# Render runs this during the build phase after dependencies are installed.
set -euo pipefail

echo "═══════════════════════════════════════════════════════════"
echo "  IntelliConsult — Build Phase"
echo "═══════════════════════════════════════════════════════════"

# 1) Print Python & dependency info
echo "→ Python version:"
python3 --version
echo ""
echo "→ Installed packages (key ones):"
pip list 2>/dev/null | grep -iE "^(Flask|SQLAlchemy|gunicorn|psycopg|Werkzeug|reportlab|Pillow)" || true
echo ""

# 2) Verify start command can import the app
echo "→ Verifying app imports cleanly..."
python3 -c "from run import app; print('✓ app imported OK:', app.name)" || {
  echo "✗ app import failed"
  exit 1
}

# 3) (Optional) Run migrations — the app auto-creates tables on first boot
#    via db.create_all() in app/__init__.py, so we skip flask db upgrade here.
#    If you adopt Alembic migrations later, uncomment:
# flask --app run db upgrade || echo "migration skipped (no migrations yet)"

# 4) Seed check — actual seeding happens on first boot when AUTO_SEED_DATA=true
echo "→ Seeding will run on first boot (AUTO_SEED_DATA=true by default)."

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  ✓ Build phase complete — ready for start command"
echo "═══════════════════════════════════════════════════════════"
