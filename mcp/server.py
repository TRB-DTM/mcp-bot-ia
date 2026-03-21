from mcp.server.fastmcp import FastMCP
from mcp.tools import shell, files, process, system

mcp = FastMCP("linux-tools")

shell.register(mcp)
files.register(mcp)
process.register(mcp)
system.register(mcp)

if __name__ == "__main__":
    mcp.run(transport="stdio")
