import logging
import os
import subprocess
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode

logger = logging.getLogger(__name__)

SCREENSHOT_DIR = Path("/tmp/mcp-screenshots")


def _send_photo_telegram(filepath: Path, chat_id: str, caption: str = "") -> bool:
    """Envía una foto directamente por la API de Telegram. Retorna True si tuvo éxito."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token or not chat_id:
        return False

    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    boundary = f"----boundary{int(time.time())}"

    # Construir multipart/form-data manualmente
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


def register(mcp):
    @mcp.tool()
    def take_screenshot(region: str = "full", chat_id: str = "") -> str:
        """Take a screenshot of the screen and send it to Telegram.
        region: 'full' for fullscreen, or 'x,y,widthxheight' for a specific area (e.g. '0,0,800x600').
        chat_id: Telegram chat ID to send the screenshot directly. Required for direct sending.
        Returns confirmation or the image path as fallback."""
        SCREENSHOT_DIR.mkdir(exist_ok=True)
        filename = f"screenshot_{int(time.time())}.png"
        filepath = SCREENSHOT_DIR / filename

        try:
            if region == "full":
                result = subprocess.run(
                    ["spectacle", "-b", "-n", "-f", "-o", str(filepath)],
                    capture_output=True, text=True, timeout=15,
                )
            else:
                try:
                    pos, size = region.split(",", 1)
                    if "," in size:
                        parts = size.split(",")
                        y = parts[0]
                        wh = parts[1]
                    else:
                        y = pos
                        pos = "0"
                        wh = size
                    result = subprocess.run(
                        ["spectacle", "-b", "-n", "-f", "-o", str(filepath)],
                        capture_output=True, text=True, timeout=15,
                    )
                    if result.returncode == 0 or filepath.exists():
                        crop_result = subprocess.run(
                            ["convert", str(filepath), "-crop", f"{region}",
                             "+repage", str(filepath)],
                            capture_output=True, text=True, timeout=10,
                        )
                        if crop_result.returncode != 0:
                            return f"Screenshot tomada pero error al recortar: {crop_result.stderr}"
                except ValueError:
                    return f"Formato de region invalido: '{region}'. Usa 'WxH+X+Y' (ej: '800x600+0+0')"

            if filepath.exists():
                size_kb = filepath.stat().st_size // 1024
                # Intento directo por Telegram API
                if chat_id and _send_photo_telegram(filepath, chat_id, f"Screenshot ({size_kb}KB)"):
                    return f"Screenshot enviada directamente al chat de Telegram ({size_kb}KB)"
                # Fallback: marcador [IMAGE:] para que el bot lo extraiga
                return f"[IMAGE:{filepath}] Screenshot guardada ({size_kb}KB)"
            else:
                stderr = result.stderr if result else "desconocido"
                return f"Error: no se genero la captura. {stderr}"

        except subprocess.TimeoutExpired:
            return "Timeout: la captura tardo demasiado"
        except Exception as e:
            return f"Error tomando screenshot: {e}"

    @mcp.tool()
    def take_window_screenshot(window_title: str = "", chat_id: str = "") -> str:
        """Take a screenshot of a specific window by its title and send it to Telegram.
        If window_title is empty, captures the active window.
        chat_id: Telegram chat ID to send the screenshot directly. Required for direct sending.
        Returns confirmation or the image path as fallback."""
        SCREENSHOT_DIR.mkdir(exist_ok=True)
        filename = f"window_{int(time.time())}.png"
        filepath = SCREENSHOT_DIR / filename

        try:
            result = subprocess.run(
                ["spectacle", "-b", "-n", "-a", "-o", str(filepath)],
                capture_output=True, text=True, timeout=15,
            )

            if filepath.exists():
                size_kb = filepath.stat().st_size // 1024
                # Intento directo por Telegram API
                if chat_id and _send_photo_telegram(filepath, chat_id, f"Screenshot de ventana ({size_kb}KB)"):
                    return f"Screenshot de ventana enviada directamente al chat de Telegram ({size_kb}KB)"
                # Fallback
                return f"[IMAGE:{filepath}] Screenshot de ventana guardada ({size_kb}KB)"
            else:
                return f"Error: no se genero la captura. {result.stderr}"

        except subprocess.TimeoutExpired:
            return "Timeout: la captura tardo demasiado"
        except Exception as e:
            return f"Error: {e}"
