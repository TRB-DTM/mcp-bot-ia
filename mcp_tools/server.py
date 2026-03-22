from pathlib import Path
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from mcp_tools.tools import shell, files, process, system, screenshot, apps, claude, web, browser, github

# Cargar .env del proyecto para tener TELEGRAM_BOT_TOKEN disponible
_project_env = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_project_env)

mcp = FastMCP("linux-tools")

shell.register(mcp)
files.register(mcp)
process.register(mcp)
system.register(mcp)
screenshot.register(mcp)
apps.register(mcp)
claude.register(mcp)
web.register(mcp)
browser.register(mcp)
github.register(mcp)

if __name__ == "__main__":
    mcp.run(transport="stdio")
