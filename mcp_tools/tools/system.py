import platform
import psutil


def register(mcp):
    @mcp.tool()
    def system_info() -> str:
        """Get system overview: CPU, RAM, disk, GPU usage."""
        cpu_percent = psutil.cpu_percent(interval=1)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")

        lines = [
            f"OS: {platform.system()} {platform.release()}",
            f"CPU: {psutil.cpu_count()} cores, {cpu_percent}% uso",
            f"RAM: {mem.used // (1024**3)}GB / {mem.total // (1024**3)}GB ({mem.percent}%)",
            f"Disco /: {disk.used // (1024**3)}GB / {disk.total // (1024**3)}GB ({disk.percent}%)",
            f"Uptime: {_format_uptime()}",
        ]

        try:
            import subprocess
            gpu = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5
            )
            if gpu.returncode == 0:
                parts = gpu.stdout.strip().split(", ")
                lines.append(f"GPU: {parts[0]}, {parts[1]}% uso, {parts[2]}MB / {parts[3]}MB VRAM")
        except Exception:
            lines.append("GPU: no disponible")

        return "\n".join(lines)

    @mcp.tool()
    def disk_usage(path: str = "/") -> str:
        """Get disk space usage for a mount point or directory."""
        try:
            usage = psutil.disk_usage(path)
            return (
                f"Ruta: {path}\n"
                f"Total: {usage.total // (1024**3)} GB\n"
                f"Usado: {usage.used // (1024**3)} GB ({usage.percent}%)\n"
                f"Libre: {usage.free // (1024**3)} GB"
            )
        except FileNotFoundError:
            return f"Ruta no encontrada: {path}"

    @mcp.tool()
    def network_info() -> str:
        """Get network interfaces and active connections summary."""
        lines = ["== Interfaces =="]
        addrs = psutil.net_if_addrs()
        for iface, addr_list in addrs.items():
            for addr in addr_list:
                if addr.family.name == "AF_INET":
                    lines.append(f"  {iface}: {addr.address}")

        conns = psutil.net_connections(kind="inet")
        listen = [c for c in conns if c.status == "LISTEN"]
        established = [c for c in conns if c.status == "ESTABLISHED"]
        lines.append(f"\n== Conexiones ==")
        lines.append(f"Escuchando: {len(listen)} puertos")
        lines.append(f"Establecidas: {len(established)}")

        if listen:
            lines.append("\nPuertos escuchando:")
            for c in listen[:15]:
                lines.append(f"  :{c.laddr.port}")

        return "\n".join(lines)

    @mcp.tool()
    def docker_status() -> str:
        """List running Docker containers and their status."""
        import subprocess
        try:
            result = subprocess.run(
                ["docker", "ps", "--format", "table {{.Names}}\t{{.Status}}\t{{.Ports}}"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode != 0:
                return f"Error: {result.stderr.strip()}"
            return result.stdout.strip() or "No hay contenedores corriendo"
        except FileNotFoundError:
            return "Docker no esta instalado"
        except subprocess.TimeoutExpired:
            return "Timeout al consultar Docker"


def _format_uptime() -> str:
    import time
    boot = psutil.boot_time()
    elapsed = int(time.time() - boot)
    days, remainder = divmod(elapsed, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, _ = divmod(remainder, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)
