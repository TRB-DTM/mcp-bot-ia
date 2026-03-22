import logging
import subprocess
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

# Apps permitidas: nombre_comun -> posibles comandos y patrones de proceso
ALLOWED_APPS = {
    "cursor": ["cursor"],
    "code": ["code"],
    "vscode": ["code"],
    "kate": ["kate"],
    "firefox": ["firefox"],
    "chrome": ["google-chrome", "chromium"],
    "brave": ["brave-browser"],
    "dolphin": ["dolphin"],
    "konsole": ["konsole"],
    "gimp": ["gimp"],
    "vlc": ["vlc"],
    "obs": ["obs"],
}

# Patrones de proceso para cerrar apps (nombre_comun -> patrones pkill)
KILL_PATTERNS = {
    "cursor": ["cursor"],
    "code": ["code"],
    "vscode": ["code"],
    "kate": ["kate"],
    "firefox": ["firefox"],
    "chrome": ["chrome", "chromium"],
    "brave": ["brave"],
    "dolphin": ["dolphin"],
    "konsole": ["konsole"],
    "gimp": ["gimp"],
    "vlc": ["vlc"],
    "obs": ["obs"],
}


def _find_command(app_name: str) -> str | None:
    """Buscar el comando real en el sistema."""
    key = app_name.lower().strip()
    candidates = ALLOWED_APPS.get(key, [key])
    for cmd in candidates:
        if shutil.which(cmd):
            return cmd
    return None


def register(mcp):
    @mcp.tool()
    def open_app(app: str, path: str = "", args: str = "") -> str:
        """Open a desktop application, optionally in a specific project or file.
        app: application name (cursor, code/vscode, kate, firefox, chrome, dolphin, konsole, gimp, vlc, obs).
        path: optional project directory or file to open (e.g. '/home/travieso/my-project').
        args: optional extra arguments.
        IMPORTANT: When the user says 'open cursor/code in X project', use this tool with app='cursor' or app='code' and path=the project directory."""
        cmd = _find_command(app)
        if not cmd:
            available = ", ".join(sorted(ALLOWED_APPS.keys()))
            return f"App '{app}' no encontrada. Disponibles: {available}"

        command = [cmd]

        if path:
            p = Path(path).expanduser()
            if not p.exists():
                return f"Ruta no existe: {path}"
            command.append(str(p))

        if args:
            command.extend(args.split())

        try:
            proc = subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            result = f"'{cmd}' abierto (PID: {proc.pid})"
            if path:
                result += f" en {path}"
            return result
        except Exception as e:
            return f"Error abriendo {cmd}: {e}"

    @mcp.tool()
    def close_app(app: str) -> str:
        """Close a running desktop application.
        app: application name to close (cursor, code/vscode, firefox, chrome, dolphin, kate, konsole, gimp, vlc, obs).
        Use this when the user says 'close/kill/stop firefox', 'cierra chrome', 'cierra el explorador', etc."""
        import time

        key = app.lower().strip()
        patterns = KILL_PATTERNS.get(key)
        if not patterns:
            available = ", ".join(sorted(KILL_PATTERNS.keys()))
            return f"App '{app}' no reconocida. Disponibles: {available}"

        # Buscar PIDs reales
        pids = set()
        for pattern in patterns:
            result = subprocess.run(
                ["pgrep", "-f", pattern],
                capture_output=True, text=True,
            )
            if result.returncode == 0:
                for line in result.stdout.strip().splitlines():
                    pid = line.strip()
                    if pid.isdigit():
                        pids.add(int(pid))

        if not pids:
            return f"'{app}' no estaba corriendo"

        # SIGTERM primero
        for pid in pids:
            try:
                subprocess.run(["kill", str(pid)], capture_output=True)
            except Exception:
                pass

        time.sleep(1)

        # Verificar si murieron, SIGKILL a los que sobrevivan
        still_alive = []
        for pid in pids:
            check = subprocess.run(["kill", "-0", str(pid)], capture_output=True)
            if check.returncode == 0:
                still_alive.append(pid)

        if still_alive:
            for pid in still_alive:
                subprocess.run(["kill", "-9", str(pid)], capture_output=True)
            time.sleep(0.5)

        # Verificación final
        survivors = []
        for pid in pids:
            check = subprocess.run(["kill", "-0", str(pid)], capture_output=True)
            if check.returncode == 0:
                survivors.append(pid)

        if survivors:
            return f"'{app}' resiste el cierre (PIDs: {survivors}). Puede requerir sudo."
        else:
            return f"'{app}' cerrado ({len(pids)} proceso(s) terminados)"
