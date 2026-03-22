import platform
import psutil


def register(mcp):
    @mcp.tool()
    def system_info() -> str:
        """Get full system status: CPU, RAM, disk, GPU, temperature, battery.
        Use this when the user asks for PC status, resource usage, temperature, battery, etc."""
        import subprocess

        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_freq = psutil.cpu_freq()
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        disk = psutil.disk_usage("/")
        disk_home = None
        try:
            disk_home = psutil.disk_usage("/home")
        except Exception:
            pass

        lines = [
            "== Sistema ==",
            f"OS: {platform.system()} {platform.release()}",
            f"Uptime: {_format_uptime()}",
            "",
            "== CPU ==",
            f"Cores: {psutil.cpu_count(logical=False)} fisicos, {psutil.cpu_count()} logicos",
            f"Uso: {cpu_percent}%",
        ]
        if cpu_freq:
            lines.append(f"Frecuencia: {cpu_freq.current:.0f} MHz")

        lines += [
            "",
            "== Memoria ==",
            f"RAM: {mem.used // (1024**2)}MB / {mem.total // (1024**2)}MB ({mem.percent}%)",
            f"Swap: {swap.used // (1024**2)}MB / {swap.total // (1024**2)}MB ({swap.percent}%)",
            "",
            "== Disco ==",
            f"/: {disk.used // (1024**3)}GB / {disk.total // (1024**3)}GB ({disk.percent}%)",
        ]
        if disk_home:
            lines.append(f"/home: {disk_home.used // (1024**3)}GB / {disk_home.total // (1024**3)}GB ({disk_home.percent}%)")

        # Temperatura
        temps = psutil.sensors_temperatures()
        if temps:
            lines.append("")
            lines.append("== Temperatura ==")
            for chip, entries in temps.items():
                for entry in entries:
                    if entry.current > 0:
                        label = entry.label or chip
                        lines.append(f"{label}: {entry.current:.0f}°C")
        else:
            try:
                sensors = subprocess.run(["sensors"], capture_output=True, text=True, timeout=5)
                if sensors.returncode == 0:
                    lines.append("")
                    lines.append("== Temperatura ==")
                    for line in sensors.stdout.splitlines():
                        if "°C" in line and ":" in line:
                            lines.append(f"  {line.strip()}")
            except Exception:
                pass

        # Batería
        battery = psutil.sensors_battery()
        if battery:
            lines.append("")
            lines.append("== Bateria ==")
            status = "Cargando" if battery.power_plugged else "Descargando"
            lines.append(f"Nivel: {battery.percent:.0f}%")
            lines.append(f"Estado: {status}")
            if battery.secsleft > 0 and not battery.power_plugged:
                mins = battery.secsleft // 60
                lines.append(f"Tiempo restante: {mins // 60}h {mins % 60}m")

        # GPU
        try:
            gpu = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5
            )
            if gpu.returncode == 0:
                parts = [p.strip() for p in gpu.stdout.strip().split(",")]
                lines.append("")
                lines.append("== GPU ==")
                lines.append(f"Modelo: {parts[0]}")
                lines.append(f"Uso: {parts[1]}%")
                lines.append(f"VRAM: {parts[2]}MB / {parts[3]}MB")
                lines.append(f"Temp: {parts[4]}°C")
        except Exception:
            pass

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
