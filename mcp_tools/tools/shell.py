import subprocess
from mcp_tools.security import validate_command, CommandDeniedError

MAX_OUTPUT = 3000


def register(mcp):
    @mcp.tool()
    def run_command(command: str, timeout: int = 30) -> str:
        """Execute a shell command on the local Linux machine.
        The command must use only whitelisted binaries.
        Returns stdout and stderr combined."""
        try:
            validate_command(command)
        except CommandDeniedError as e:
            return f"BLOQUEADO: {e}"

        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=min(timeout, 120),
                cwd="/home/travieso",
            )
            output = result.stdout
            if result.stderr:
                output += f"\n[stderr]: {result.stderr}"
            if result.returncode != 0:
                output += f"\n[exit code]: {result.returncode}"
            if len(output) > MAX_OUTPUT:
                output = output[:MAX_OUTPUT] + "\n... [truncado]"
            return output or "(sin salida)"
        except subprocess.TimeoutExpired:
            return f"Timeout: el comando tardo mas de {timeout}s"
        except Exception as e:
            return f"Error ejecutando comando: {e}"

    @mcp.tool()
    def run_script(script: str, timeout: int = 60) -> str:
        """Execute a multi-line bash script.
        Each line is validated against the security whitelist."""
        for line in script.strip().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                validate_command(line)
            except CommandDeniedError as e:
                return f"BLOQUEADO en linea '{line}': {e}"

        try:
            result = subprocess.run(
                ["bash", "-e"],
                input=script,
                capture_output=True,
                text=True,
                timeout=min(timeout, 120),
                cwd="/home/travieso",
            )
            output = result.stdout
            if result.stderr:
                output += f"\n[stderr]: {result.stderr}"
            if result.returncode != 0:
                output += f"\n[exit code]: {result.returncode}"
            if len(output) > MAX_OUTPUT:
                output = output[:MAX_OUTPUT] + "\n... [truncado]"
            return output or "(sin salida)"
        except subprocess.TimeoutExpired:
            return f"Timeout: el script tardo mas de {timeout}s"
        except Exception as e:
            return f"Error ejecutando script: {e}"
