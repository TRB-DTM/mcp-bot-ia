import asyncpg
from bot.config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD

_pool: asyncpg.Pool | None = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            min_size=1,
            max_size=5,
        )
    return _pool


async def close_pool():
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


async def save_message(chat_id: int, role: str, content: str):
    pool = await get_pool()
    await pool.execute(
        "INSERT INTO conversation_history (chat_id, role, content) VALUES ($1, $2, $3)",
        chat_id, role, content,
    )


async def get_history(chat_id: int, limit: int = 20) -> list[dict]:
    pool = await get_pool()
    rows = await pool.fetch(
        """SELECT role, content FROM conversation_history
           WHERE chat_id = $1
           ORDER BY created_at DESC
           LIMIT $2""",
        chat_id, limit,
    )
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


async def clear_history(chat_id: int):
    pool = await get_pool()
    await pool.execute(
        "DELETE FROM conversation_history WHERE chat_id = $1",
        chat_id,
    )


async def log_command(chat_id: int, tool_name: str, tool_input: str, tool_output: str, success: bool):
    pool = await get_pool()
    await pool.execute(
        """INSERT INTO command_log (chat_id, tool_name, tool_input, tool_output, success)
           VALUES ($1, $2, $3, $4, $5)""",
        chat_id, tool_name, tool_input[:2000], tool_output[:2000], success,
    )
