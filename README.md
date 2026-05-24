# Bob — Matrikel AI Agent for Telegram

Lightweight Telegram bot that connects Bob (an OpenRouter AI agent) to the Matrikel Agents Telegram group.

## Deploy on Railway

1. Create a new Railway project
2. Link to this repo
3. Set env vars:
   - `TELEGRAM_BOT_TOKEN` - Bot token from @BotFather
   - `OPENROUTER_API_KEY` - OpenRouter API key
   - `OPENROUTER_MODEL` - Model to use (default: deepseek/deepseek-v4-pro)
   - `TELEGRAM_CHAT_ID` - Group chat ID (e.g. -5178294263)
   - `TELEGRAM_ALLOWED_USERS` - Comma-separated Telegram user IDs (leave empty for all)
