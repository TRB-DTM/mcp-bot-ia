import logging
import subprocess

logger = logging.getLogger(__name__)


def register(mcp):
    @mcp.tool()
    def gh_command(command: str) -> str:
        """Execute a GitHub CLI (gh) command and return the output.
        command: the gh subcommand to run (WITHOUT the 'gh' prefix).
        Examples:
          - 'repo list' - list your repos
          - 'repo view owner/repo' - view repo details
          - 'pr list --repo owner/repo' - list pull requests
          - 'pr create --title "fix" --body "desc"' - create a PR
          - 'issue list --repo owner/repo' - list issues
          - 'issue create --title "bug" --body "desc"' - create issue
          - 'pr view 123 --repo owner/repo' - view PR details
          - 'pr merge 123 --repo owner/repo' - merge a PR
          - 'release list --repo owner/repo' - list releases
          - 'api repos/owner/repo' - raw API call
          - 'auth status' - check auth status
          - 'repo clone owner/repo' - clone a repo
        Use this for any GitHub operation: repos, PRs, issues, releases, actions, gists, etc."""
        if not command.strip():
            return "Error: comando vacio. Ejemplo: 'repo list'"

        # Bloquear comandos destructivos sin contexto
        blocked = ["repo delete", "repo archive"]
        for b in blocked:
            if command.strip().startswith(b):
                return f"Comando bloqueado por seguridad: '{b}'. Requiere confirmacion manual."

        full_cmd = ["gh"] + command.strip().split()

        try:
            result = subprocess.run(
                full_cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )

            output = result.stdout.strip()
            if result.returncode != 0:
                error = result.stderr.strip()
                if output:
                    output += f"\n\n[Error]: {error}"
                else:
                    output = f"Error: {error}"

            if not output:
                output = "(comando ejecutado sin output)"

            if len(output) > 3000:
                output = output[:3000] + "\n... [truncado]"

            return output

        except subprocess.TimeoutExpired:
            return "Timeout: el comando gh tardo mas de 30 segundos"
        except FileNotFoundError:
            return "Error: gh CLI no esta instalado"
        except Exception as e:
            return f"Error ejecutando gh: {e}"
