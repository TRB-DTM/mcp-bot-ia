import logging
import os
import subprocess
import time
from pathlib import Path
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)

SCREENSHOT_DIR = Path("/tmp/mcp-screenshots")


def _send_photo_telegram(filepath: Path, chat_id: str, caption: str = "") -> bool:
    """Envía una foto directamente por la API de Telegram. Retorna True si tuvo éxito."""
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


def register(mcp):
    @mcp.tool()
    def take_screenshot(mode: str = "full", chat_id: str = "") -> str:
        """Take a screenshot and send it to Telegram.
        mode: 'full' for fullscreen (default), 'window' for active window, or 'WxH+X+Y' to crop a region (e.g. '800x600+0+0').
        chat_id: Telegram chat ID to send the screenshot directly (required).
        IMPORTANT: For any screenshot request (screen, desktop, capture, etc.) use mode='full'. Only use mode='window' if the user explicitly asks for a specific window."""
        SCREENSHOT_DIR.mkdir(exist_ok=True)
        filename = f"screenshot_{int(time.time())}.png"
        filepath = SCREENSHOT_DIR / filename

        try:
            if mode == "window":
                # Captura de ventana activa
                result = subprocess.run(
                    ["spectacle", "-b", "-n", "-a", "-o", str(filepath)],
                    capture_output=True, text=True, timeout=15,
                )
            else:
                # Captura de pantalla completa
                result = subprocess.run(
                    ["spectacle", "-b", "-n", "-f", "-o", str(filepath)],
                    capture_output=True, text=True, timeout=15,
                )
                # Si es region específica, recortar
                if mode not in ("full", "") and filepath.exists():
                    crop_result = subprocess.run(
                        ["convert", str(filepath), "-crop", mode,
                         "+repage", str(filepath)],
                        capture_output=True, text=True, timeout=10,
                    )
                    if crop_result.returncode != 0:
                        return f"Screenshot tomada pero error al recortar: {crop_result.stderr}"

            if filepath.exists():
                size_kb = filepath.stat().st_size // 1024
                caption = f"Screenshot ({size_kb}KB)"
                if mode == "window":
                    caption = f"Screenshot ventana ({size_kb}KB)"
                # Envío directo por Telegram API
                if chat_id and _send_photo_telegram(filepath, chat_id, caption):
                    return f"Screenshot enviada directamente al chat de Telegram ({size_kb}KB)"
                # Fallback
                return f"[IMAGE:{filepath}] {caption}"
            else:
                stderr = result.stderr if result else "desconocido"
                return f"Error: no se genero la captura. {stderr}"

        except subprocess.TimeoutExpired:
            return "Timeout: la captura tardo demasiado"
        except Exception as e:
            return f"Error tomando screenshot: {e}"
