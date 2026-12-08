# Crea una invitacion de rol "editor" (Edicion y generacion) y guarda el token en private\ultima_invitacion.txt
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from portal_compartido import AccessStore, PRIVATE
s = AccessStore()
row = s.db.execute("SELECT id FROM users WHERE role='admin' ORDER BY id LIMIT 1").fetchone()
if not row:
    raise SystemExit("No hay usuario admin")
tok = s.create_invite(row["id"], "editor")
(PRIVATE / "ultima_invitacion.txt").write_text(tok, encoding="utf-8")
print("Invitacion creada")
