#!/usr/bin/env python3
"""Hook Stop de Claude Code: commit automatico con mensaje inteligente.

- Lee el JSON del hook por stdin (campo stop_hook_active, cwd).
- git add -A; desindexa ficheros peligrosos (secretos, >5 MB); commit.
- Mensaje: heuristico por ficheros (gratis) o, con AUTOCOMMIT_LLM=1, `claude -p`
  con un modelo barato (solo ve nombres y numstat, nunca el contenido).
- Nunca bloquea a Claude: siempre sale con 0. Log en .git/auto_commit.log.
No hace push. No guarda credenciales.
"""
import json, os, re, subprocess, sys, time

MAX_BYTES = 5 * 1024 * 1024
# Secretos y volcados: nunca al commit. Los .xlsx/.csv SI se commitean (datos y salidas del proyecto): si el
# repositorio del proyecto va a ser publico o contiene datos personales, anadirlos a .gitignore.
BAD_NAMES = re.compile(r"(^|/)(\.env[^/]*|.*\.(pem|key|p12|pfx|kdbx|db|sqlite3?|dump|zip|7z|bak)|id_rsa[^/]*|credentials[^/]*\.json|[^/]*secret[^/]*)$", re.I)
BAD_LINES = re.compile(
    r"(-----BEGIN [A-Z ]*PRIVATE KEY-----|AKIA[0-9A-Z]{16}|sk-ant-[A-Za-z0-9_-]{10,}|ghp_[A-Za-z0-9]{20,}"
    r"|xox[bp]-[A-Za-z0-9-]{10,}|(password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]\s*['\"]?[^\s'\"]{6,})", re.I)
JUNK = re.compile(r"(^|/)(__pycache__/|.*\.pyc$|\.DS_Store$|.*~$)")  # basura: nunca al commit
PUBLIC_OK = re.compile(r"[:=]\s*['\"]?admin['\"]?\s*$", re.I)  # admin/admin por defecto de una base local desechable


def git(*a, check=False, **kw):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=check, **kw)


def log(msg):
    try:
        with open(os.path.join(".git", "auto_commit.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def staged():
    return [l for l in git("diff", "--cached", "--name-only", "-z").stdout.split("\0") if l]


def unstage(path, why):
    git("reset", "-q", "--", path)
    log(f"NO commiteado {path}: {why}")
    print(f"auto_commit: {path} excluido ({why})", file=sys.stderr)


def filter_staged():
    for p in staged():
        if JUNK.search(p):
            git("reset", "-q", "--", p)
        elif BAD_NAMES.search(p):
            unstage(p, "nombre de fichero sensible")
        elif os.path.isfile(p) and os.path.getsize(p) > MAX_BYTES:
            unstage(p, "mas de 5 MB")
    cur = None
    for line in git("diff", "--cached", "-U0", "--no-color").stdout.splitlines():
        if line.startswith("+++ b/"):
            cur = line[6:]
        elif line.startswith("+") and not line.startswith("+++") and cur:
            if BAD_LINES.search(line) and not PUBLIC_OK.search(line.strip()):
                unstage(cur, "posible secreto en el contenido")
                cur = None


TEMAS = (("carga", "carga"), ("cuadre", "cuadre"), ("calidad", "calidad"), ("audit", "calidad"),
         ("panel", "panel"), ("plan", "plan"), ("readme", "docs"))


def heuristic(files, numstat):
    # primero los ficheros del trabajo; los de .claude/ solo si no hay otros
    trabajo = [f for f in files if not f.startswith(".claude/")] or files
    low = " ".join(trabajo).lower()
    temas = []
    for clave, tema in TEMAS:
        if clave in low and tema not in temas:
            temas.append(tema)
    exts = {os.path.splitext(f)[1] for f in trabajo}
    if temas:
        tipo = "+".join(temas[:2])
    elif exts <= {".md", ".txt", ".html", ".tsv"}:
        tipo = "docs"
    elif any(f.endswith((".py", ".sh")) for f in trabajo):
        tipo = "codigo"
    else:
        tipo = "cambios"
    names = ", ".join(os.path.basename(f) for f in trabajo[:3]) + (f" y {len(trabajo) - 3} mas" if len(trabajo) > 3 else "")
    return f"{tipo}: {names}", numstat


def llm_message(files, numstat):
    prompt = ("Escribe UN mensaje de commit en espanol, en una sola linea de maximo 70 caracteres, "
              "formato 'tipo: resumen' (tipo: carga, cuadre, panel, docs, fix, refactor). "
              "Solo la linea, sin comillas. Ficheros cambiados (+/-):\n" + numstat)
    env = dict(os.environ, AUTOCOMMIT_RUNNING="1")
    try:
        r = subprocess.run(
            ["claude", "-p", prompt, "--model", os.environ.get("AUTOCOMMIT_MODEL", "haiku"),
             "--max-turns", "1", "--max-budget-usd", "0.02", "--no-session-persistence", "--output-format", "text"],
            capture_output=True, text=True, timeout=40, env=env)
        msg = (r.stdout or "").strip().splitlines()[0].strip() if r.returncode == 0 and r.stdout.strip() else ""
        if 5 <= len(msg) <= 100 and "\n" not in msg:
            return msg
    except Exception as e:  # sin red, sin claude, timeout...
        log(f"LLM no disponible: {e}")
    return None


def main():
    if os.environ.get("AUTOCOMMIT_RUNNING"):      # evita recursion: claude -p dispararia este Stop
        return
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    if data.get("stop_hook_active"):               # ver doc de hooks: evitar bucles de Stop
        return
    if data.get("cwd"):
        os.chdir(data["cwd"])
    if git("rev-parse", "--is-inside-work-tree").stdout.strip() != "true":
        return
    git("add", "-A")
    filter_staged()
    files = staged()
    if not files:
        return
    numstat = git("diff", "--cached", "--numstat").stdout.strip()
    subject, body = heuristic(files, numstat)
    if os.environ.get("AUTOCOMMIT_LLM") == "1":
        subject = llm_message(files, numstat) or subject
    msg = subject + "\n\n" + body
    ident = []
    if not git("config", "user.name").stdout.strip():
        ident = ["-c", "user.name=auto-commit", "-c", "user.email=auto-commit@localhost"]
    r = git(*ident, "commit", "-q", "-m", msg)
    log(f"commit rc={r.returncode} {subject!r} {r.stderr.strip()[:200]}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"error: {e}")
    sys.exit(0)
