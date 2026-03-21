import subprocess
import psutil


def register(mcp):
    @mcp.tool()
    def list_processes(sort_by: str = "cpu", limit: int = 10) -> str:
        """List running processes sorted by CPU or memory usage.
        sort_by: 'cpu' or 'mem'. limit: max processes to show."""
        procs = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
            try:
                info = p.info
                procs.append(info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        key = "cpu_percent" if sort_by == "cpu" else "memory_percent"
        procs.sort(key=lambda x: x.get(key, 0) or 0, reverse=True)

        lines = [f"{'PID':>7}  {'CPU%':>5}  {'MEM%':>5}  NOMBRE"]
        for p in procs[:limit]:
            lines.append(
                f"{p['pid']:>7}  {p['cpu_percent'] or 0:>5.1f}  "
                f"{p['memory_percent'] or 0:>5.1f}  {p['name']}"
            )

        return "\n".join(lines)

    @mcp.tool()
    def kill_process(pid: int, signal: str = "TERM") -> str:
        """Kill a process by PID. Signal can be TERM (graceful) or KILL (force)."""
        try:
            proc = psutil.Process(pid)
            name = proc.name()
        except psutil.NoSuchProcess:
            return f"Proceso {pid} no existe"

        # Block killing critical processes
        protected = {"systemd", "init", "sshd", "Xorg", "Xwayland", "gdm", "sddm", "dockerd"}
        if name in protected:
            return f"BLOQUEADO: no se puede matar proceso protegido '{name}'"

        try:
            if signal == "KILL":
                proc.kill()
            else:
                proc.terminate()
            return f"Señal {signal} enviada a {name} (PID {pid})"
        except psutil.AccessDenied:
            return f"Sin permisos para matar {name} (PID {pid})"
        except Exception as e:
            return f"Error: {e}"

    @mcp.tool()
    def service_status(service_name: str) -> str:
        """Check the status of a systemd service."""
        try:
            result = subprocess.run(
                ["systemctl", "status", service_name],
                capture_output=True, text=True, timeout=10
            )
            output = result.stdout.strip()
            if len(output) > 2000:
                output = output[:2000] + "\n... [truncado]"
            return output or result.stderr.strip()
        except subprocess.TimeoutExpired:
            return "Timeout consultando servicio"
        except Exception as e:
            return f"Error: {e}"
