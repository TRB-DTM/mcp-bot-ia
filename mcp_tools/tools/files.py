import os
import stat
from datetime import datetime
from pathlib import Path

from mcp_tools.security import validate_file_path, CommandDeniedError

MAX_OUTPUT = 3000


def register(mcp):
    @mcp.tool()
    def read_file(path: str, max_lines: int = 100) -> str:
        """Read the contents of a file. Returns up to max_lines lines."""
        try:
            resolved = validate_file_path(path, write=False)
        except CommandDeniedError as e:
            return f"BLOQUEADO: {e}"

        if not resolved.is_file():
            return f"No existe o no es archivo: {path}"

        try:
            with open(resolved) as f:
                lines = []
                for i, line in enumerate(f):
                    if i >= max_lines:
                        lines.append(f"\n... [truncado a {max_lines} lineas]")
                        break
                    lines.append(line)
            content = "".join(lines)
            if len(content) > MAX_OUTPUT:
                content = content[:MAX_OUTPUT] + "\n... [truncado]"
            return content or "(archivo vacio)"
        except PermissionError:
            return f"Sin permisos para leer: {path}"
        except Exception as e:
            return f"Error leyendo archivo: {e}"

    @mcp.tool()
    def write_file(path: str, content: str) -> str:
        """Write content to a file. Only allowed in whitelisted directories."""
        try:
            resolved = validate_file_path(path, write=True)
        except CommandDeniedError as e:
            return f"BLOQUEADO: {e}"

        try:
            resolved.parent.mkdir(parents=True, exist_ok=True)
            with open(resolved, "w") as f:
                f.write(content)
            return f"Escrito: {resolved} ({len(content)} bytes)"
        except Exception as e:
            return f"Error escribiendo: {e}"

    @mcp.tool()
    def list_directory(path: str = ".", recursive: bool = False) -> str:
        """List directory contents. Set recursive=True for tree view."""
        try:
            resolved = validate_file_path(path, write=False)
        except CommandDeniedError as e:
            return f"BLOQUEADO: {e}"

        if not resolved.is_dir():
            return f"No es directorio: {path}"

        lines = []
        try:
            if recursive:
                for root, dirs, files in os.walk(resolved):
                    level = len(Path(root).relative_to(resolved).parts)
                    indent = "  " * level
                    lines.append(f"{indent}{Path(root).name}/")
                    for f in sorted(files)[:50]:
                        lines.append(f"{indent}  {f}")
                    if len(lines) > 200:
                        lines.append("... [truncado]")
                        break
            else:
                entries = sorted(resolved.iterdir())
                for entry in entries[:100]:
                    prefix = "d " if entry.is_dir() else "f "
                    size = ""
                    if entry.is_file():
                        s = entry.stat().st_size
                        if s > 1024 * 1024:
                            size = f" ({s // (1024*1024)}MB)"
                        elif s > 1024:
                            size = f" ({s // 1024}KB)"
                    lines.append(f"{prefix}{entry.name}{size}")
                if len(entries) > 100:
                    lines.append(f"... y {len(entries) - 100} mas")
        except PermissionError:
            return f"Sin permisos: {path}"

        return "\n".join(lines) or "(directorio vacio)"

    @mcp.tool()
    def search_files(pattern: str, path: str = ".") -> str:
        """Search for files matching a glob pattern."""
        try:
            resolved = validate_file_path(path, write=False)
        except CommandDeniedError as e:
            return f"BLOQUEADO: {e}"

        if not resolved.is_dir():
            return f"No es directorio: {path}"

        matches = []
        try:
            for match in resolved.rglob(pattern):
                matches.append(str(match))
                if len(matches) >= 50:
                    matches.append("... [truncado a 50 resultados]")
                    break
        except Exception as e:
            return f"Error buscando: {e}"

        return "\n".join(matches) or f"Sin resultados para '{pattern}'"

    @mcp.tool()
    def file_info(path: str) -> str:
        """Get file metadata: size, permissions, modification date."""
        try:
            resolved = validate_file_path(path, write=False)
        except CommandDeniedError as e:
            return f"BLOQUEADO: {e}"

        if not resolved.exists():
            return f"No existe: {path}"

        try:
            st = resolved.stat()
            perms = stat.filemode(st.st_mode)
            mtime = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
            size = st.st_size

            return (
                f"Ruta: {resolved}\n"
                f"Tipo: {'directorio' if resolved.is_dir() else 'archivo'}\n"
                f"Tamaño: {size:,} bytes\n"
                f"Permisos: {perms}\n"
                f"Modificado: {mtime}"
            )
        except Exception as e:
            return f"Error: {e}"
