import logging
import subprocess
import shutil
from urllib.request import urlopen, Request
from urllib.parse import quote_plus
import re

logger = logging.getLogger(__name__)

BROWSER_CMDS = {
    "firefox": "firefox",
    "chrome": "google-chrome",
    "chromium": "chromium",
    "brave": "brave-browser",
}


def _find_browser() -> str | None:
    """Encontrar navegador disponible."""
    for cmd in ["brave-browser", "firefox", "google-chrome", "chromium"]:
        if shutil.which(cmd):
            return cmd
    return None


def _open_in_browser(url: str, browser: str = "") -> str:
    """Abrir URL en navegador. Retorna mensaje de resultado."""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    cmd = None
    if browser:
        cmd = BROWSER_CMDS.get(browser.lower().strip())
        if cmd and not shutil.which(cmd):
            return f"Navegador '{browser}' no encontrado"
    if not cmd:
        cmd = _find_browser()
    if not cmd:
        return "No se encontro ningun navegador instalado"

    try:
        subprocess.Popen(
            [cmd, url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return f"Abierto en {cmd}: {url}"
    except Exception as e:
        return f"Error: {e}"


def register(mcp):
    @mcp.tool()
    def open_url(url: str, browser: str = "") -> str:
        """Open a URL in the web browser.
        url: the URL to open (e.g. 'https://youtube.com', 'google.com', 'github.com').
        browser: optional browser name ('firefox', 'chrome', 'brave'). If empty, uses default.
        Use this when the user says 'open youtube', 'open github in brave', 'go to google.com', etc."""
        return _open_in_browser(url, browser)

    @mcp.tool()
    def web_search(query: str, open_in_browser: bool = False, browser: str = "") -> str:
        """Search the web and return text results, or open the search in a browser.
        query: what to search for.
        open_in_browser: if True, opens Google search in the browser instead of returning text.
        browser: optional browser name ('firefox', 'chrome', 'brave').
        Use this for web search requests. Default returns text results.
        If user says 'search X in the browser/firefox/brave', set open_in_browser=True."""
        if open_in_browser:
            search_url = f"https://www.google.com/search?q={quote_plus(query)}"
            result = _open_in_browser(search_url, browser)
            return f"Busqueda '{query}' - {result}"

        # Busqueda por texto: DuckDuckGo lite
        try:
            ddg_url = f"https://lite.duckduckgo.com/lite/?q={quote_plus(query)}"
            req = Request(ddg_url, headers={"User-Agent": "Mozilla/5.0"})
            resp = urlopen(req, timeout=10)
            html = resp.read().decode("utf-8", errors="ignore")

            results = []
            links = re.findall(r'<a[^>]+rel="nofollow"[^>]+href="([^"]+)"[^>]*>\s*(.*?)\s*</a>', html, re.DOTALL)
            snippets = re.findall(r'<td[^>]*class="result-snippet"[^>]*>(.*?)</td>', html, re.DOTALL)

            for i, (url, title) in enumerate(links[:7]):
                title = re.sub(r'<[^>]+>', '', title).strip()
                snippet = ""
                if i < len(snippets):
                    snippet = re.sub(r'<[^>]+>', '', snippets[i]).strip()
                if title and url.startswith("http"):
                    entry = f"{i+1}. {title}\n   {url}"
                    if snippet:
                        entry += f"\n   {snippet}"
                    results.append(entry)

            if not results:
                search_url = f"https://www.google.com/search?q={quote_plus(query)}"
                return f"Sin resultados para '{query}'. URL: {search_url}"

            output = f"Resultados para '{query}':\n\n" + "\n\n".join(results)
            if len(output) > 3000:
                output = output[:3000] + "\n... [truncado]"
            return output

        except Exception as e:
            search_url = f"https://www.google.com/search?q={quote_plus(query)}"
            return f"Error buscando: {e}. URL: {search_url}"
