CREATE TABLE IF NOT EXISTS conversation_history (
    id BIGSERIAL PRIMARY KEY,
    chat_id BIGINT NOT NULL,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_conversation_chat_id ON conversation_history(chat_id);
CREATE INDEX idx_conversation_created_at ON conversation_history(created_at);

CREATE TABLE IF NOT EXISTS command_log (
    id BIGSERIAL PRIMARY KEY,
    chat_id BIGINT NOT NULL,
    tool_name VARCHAR(100) NOT NULL,
    tool_input TEXT,
    tool_output TEXT,
    success BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_command_log_chat_id ON command_log(chat_id);
