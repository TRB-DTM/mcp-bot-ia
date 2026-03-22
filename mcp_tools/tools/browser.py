import asyncio
import logging
import os
import time
from pathlib import Path

logger = logging.getLogger(__name__)

SCREENSHOT_DIR = Path("/tmp/mcp-screenshots")


def _send_photo_telegram(filepath: Path, chat_id: str, caption: str = "") -> bool:
    """Envía una foto directamente por la API de Telegram."""
    from urllib.request import Request, urlopen

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token or not chat_id:
        return False

    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    boundary = f"----boundary{int(time.time())}"

    parts = []
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat_id}")
    if caption:
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n{caption}")

    with open(filepath, "rb") as f:
        file_data = f.read()

    body = "\r\n".join(parts).encode("utf-8")
    body += f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"{filepath.name}\"\r\nContent-Type: image/png\r\n\r\n".encode("utf-8")
    body += file_data
    body += f"\r\n--{boundary}--\r\n".encode("utf-8")

    try:
        req = Request(url, data=body, method="POST")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        resp = urlopen(req, timeout=15)
        return resp.status == 200
    except Exception as e:
        logger.warning(f"Error enviando foto por Telegram: {e}")
        return False


async def _run_browser_action(url: str, action: str = "", wait: int = 3, screenshot: bool = False, chat_id: str = "") -> str:
    """Ejecutar acción en navegador con Playwright."""
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            executable_path="/usr/bin/brave-browser",
        )
        page = await browser.new_page()

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(wait * 1000)

            result_parts = [f"Navegado a: {page.url}"]
            title = await page.title()
            if title:
                result_parts.append(f"Titulo: {title}")

            if action:
                action_result = await _execute_action(page, action)
                result_parts.append(action_result)
                await page.wait_for_timeout(2000)

            if screenshot and chat_id:
                SCREENSHOT_DIR.mkdir(exist_ok=True)
                filepath = SCREENSHOT_DIR / f"browser_{int(time.time())}.png"
                await page.screenshot(path=str(filepath))
                size_kb = filepath.stat().st_size // 1024
                if _send_photo_telegram(filepath, chat_id, f"Browser: {title} ({size_kb}KB)"):
                    result_parts.append("Screenshot enviada por Telegram")
                else:
                    result_parts.append(f"[IMAGE:{filepath}]")

            # No cerrar el navegador para que el usuario lo vea
            # browser permanece abierto
            return "\n".join(result_parts)

        except Exception as e:
            await browser.close()
            return f"Error: {e}"


async def _execute_action(page, action: str) -> str:
    """Ejecutar una acción en la página."""
    action = action.strip().lower()

    # click:selector o click:texto
    if action.startswith("click:"):
        target = action[6:].strip()
        try:
            # Primero intentar como selector CSS
            el = page.locator(target).first
            if await el.count() > 0:
                await el.click()
                return f"Click en: {target}"
        except Exception:
            pass
        # Intentar como texto visible
        try:
            el = page.get_by_text(target, exact=False).first
            await el.click()
            return f"Click en texto: {target}"
        except Exception:
            return f"No se encontro elemento: {target}"

    # type:selector:texto
    if action.startswith("type:"):
        parts = action[5:].split(":", 1)
        if len(parts) == 2:
            selector, text = parts
            try:
                await page.locator(selector.strip()).first.fill(text.strip())
                return f"Escrito '{text.strip()}' en {selector.strip()}"
            except Exception as e:
                return f"Error escribiendo: {e}"

    # search:texto (buscar en input de búsqueda)
    if action.startswith("search:"):
        text = action[7:].strip()
        try:
            # Buscar campo de búsqueda común
            for selector in ['input[type="search"]', 'input[name="search_query"]', 'input[name="q"]', 'input[type="text"]']:
                el = page.locator(selector).first
                if await el.count() > 0:
                    await el.fill(text)
                    await el.press("Enter")
                    await page.wait_for_timeout(2000)
                    return f"Buscado: '{text}'"
            return "No se encontro campo de busqueda"
        except Exception as e:
            return f"Error buscando: {e}"

    # play (hacer clic en primer video/play button)
    if action == "play":
        try:
            # YouTube: primer thumbnail de video
            for selector in ['a#video-title', 'ytd-video-renderer a', '.yt-simple-endpoint', 'a[href*="watch"]']:
                el = page.locator(selector).first
                if await el.count() > 0:
                    await el.click()
                    await page.wait_for_timeout(2000)
                    return f"Reproduciendo: {await page.title()}"
            return "No se encontro video para reproducir"
        except Exception as e:
            return f"Error reproduciendo: {e}"

    return f"Accion no reconocida: {action}"


def register(mcp):
    @mcp.tool()
    def browse(url: str, action: str = "", wait: int = 3, screenshot: bool = False, chat_id: str = "") -> str:
        """Navigate to a URL in a real browser and optionally perform actions.
        url: URL to navigate to (e.g. 'youtube.com', 'https://google.com').
        action: optional action to perform on the page:
          - 'click:selector' or 'click:visible text' - click an element
          - 'search:text' - type in search box and press Enter
          - 'play' - click first video (works on YouTube)
          - 'type:selector:text' - type text in a field
        wait: seconds to wait after page load (default 3).
        screenshot: if True, takes a screenshot and sends via Telegram.
        chat_id: Telegram chat ID for sending screenshots.
        Use this for browser automation: 'play lofi on youtube', 'search X on google', 'navigate to X and click Y'.
        The browser window stays open so the user can see and interact with it."""
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        try:
            loop = asyncio.new_event_loop()
            result = loop.run_until_complete(
                _run_browser_action(url, action, wait, screenshot, chat_id)
            )
            loop.close()
            return result
        except Exception as e:
            return f"Error del navegador: {e}"

    @mcp.tool()
    def play_video(query: str, chat_id: str = "") -> str:
        """Search and play a video on YouTube. Opens a real browser, searches, and plays the first result.
        query: what to play (e.g. 'lofi hip hop', 'bad bunny', 'tutorial python').
        chat_id: Telegram chat ID (for optional screenshot).
        Use this when user says 'play X', 'reproduce X', 'pon X en youtube', 'pon musica', etc."""
        from urllib.parse import quote_plus

        url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"

        try:
            loop = asyncio.new_event_loop()
            result = loop.run_until_complete(
                _run_browser_action(url, "play", wait=3, screenshot=False, chat_id=chat_id)
            )
            loop.close()
            return result
        except Exception as e:
            return f"Error: {e}"
