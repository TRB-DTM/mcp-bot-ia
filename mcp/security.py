import shlex
import re
from pathlib import Path

ALLOWED_BINARIES = {
    # Info / lectura
    "ls", "cat", "head", "tail", "wc", "find", "grep", "rg",
    "file", "stat", "du", "df", "free", "uptime", "uname",
    "whoami", "hostname", "date", "cal", "env", "printenv",
    # Desarrollo
    "git", "python3", "python", "pip", "node", "npm", "npx",
    "cargo", "rustc", "go", "make", "cmake",
    "docker", "docker-compose",
    # Red
    "curl", "wget", "ping", "ip", "ss", "dig", "nslookup", "traceroute",
    # Procesos
    "ps", "top", "htop", "kill", "pgrep", "pidof", "lsof",
    # Sistema
    "systemctl", "journalctl", "lsblk", "lsusb", "lspci",
    "nvidia-smi", "sensors", "dmidecode",
    # Texto
    "awk", "sed", "sort", "uniq", "cut", "tr", "jq", "xargs",
    "tee", "diff", "comm", "paste",
    # Archivos
    "cp", "mv", "mkdir", "touch", "ln", "chmod", "chown",
    "tar", "zip", "unzip", "gzip", "gunzip", "bzip2",
    # Paquetes (lectura)
    "apt", "dpkg", "snap",
    # Miscelanea
    "echo", "printf", "test", "true", "false", "which", "whereis",
    "xdg-open", "code",
}

BLOCKED_PATTERNS = [
    r"\bsudo\b",
    r"\brm\s+-rf\s+/\s*$",
    r"\brm\s+-rf\s+/[^/]",
    r"\b(passwd|shadow)\b",
    r"\bchmod\s+777\b",
    r"\b(mkfs|fdisk|parted|cfdisk)\b",
    r"\breboot\b",
    r"\bshutdown\b",
    r"\bpoweroff\b",
    r"\bhalt\b",
    r"\bdd\s+",
    r"\b>\s*/dev/",
    r"/etc/(passwd|shadow|sudoers)",
    r"~/.ssh/",
    r"\.env\b",
    r"\biptables\b",
    r"\bufw\b",
    r"\bsystemctl\s+(enable|disable|mask)\b",
    r"\bapt\s+(install|remove|purge|autoremove)\b",
    r"\bdpkg\s+(-i|--install|-r|--remove)\b",
]

ALLOWED_WRITE_DIRS = [
    Path("/home/travieso/0.1Proyectos-Pro"),
    Path("/home/travieso/tmp"),
    Path("/tmp/mcp-bot"),
]

SENSITIVE_PATHS = {".ssh", ".gnupg", ".env", "shadow", "sudoers", ".netrc"}


class CommandDeniedError(Exception):
    pass


def validate_command(command: str) -> None:
    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, command):
            raise CommandDeniedError(
                f"Comando bloqueado por politica de seguridad: patron '{pattern}'"
            )

    for segment in re.split(r"[|;&]", command):
        segment = segment.strip()
        if not segment:
            continue
        try:
            tokens = shlex.split(segment)
        except ValueError:
            raise CommandDeniedError("Comando malformado")

        if not tokens:
            continue

        binary = Path(tokens[0]).name
        if binary not in ALLOWED_BINARIES:
            raise CommandDeniedError(
                f"Binario '{binary}' no esta en la whitelist"
            )


def validate_file_path(path: str, write: bool = False) -> Path:
    resolved = Path(path).expanduser().resolve()

    for part in resolved.parts:
        if part in SENSITIVE_PATHS:
            raise CommandDeniedError(f"Acceso a '{part}' esta bloqueado")

    if write:
        if not any(resolved.is_relative_to(d) for d in ALLOWED_WRITE_DIRS):
            raise CommandDeniedError(
                f"Escritura denegada: {path} fuera de directorios permitidos"
            )

    return resolved
