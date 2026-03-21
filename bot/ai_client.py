import httpx
from bot.config import BRIDGE_URL, OLLAMA_MODEL
from bot import db


class AIClient:
    def __init__(self):
        self.base_url = BRIDGE_URL
        self.model = OLLAMA_MODEL

    async def chat(self, chat_id: int, message: str) -> str:
        """Send message to Ollama via bridge, return response."""
        await db.save_message(chat_id, "user", message)

        history = await db.get_history(chat_id, limit=20)

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": history,
                    "stream": False,
                },
            )
            response.raise_for_status()
            data = response.json()

        assistant_msg = data["message"]["content"]
        await db.save_message(chat_id, "assistant", assistant_msg)

        return assistant_msg

    async def clear(self, chat_id: int):
        await db.clear_history(chat_id)
