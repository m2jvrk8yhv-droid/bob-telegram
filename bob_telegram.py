#!/usr/bin/env python3
"""
Bob — Matrikel AI Agent for Telegram.
Lightweight Telegram bot that connects to OpenRouter API.
Runs on Railway 24/7 so Bob is always available in the group.
"""
import os
import sys
import json
import asyncio
import logging
import httpx
from datetime import datetime

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("bob-telegram")

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
OPENROUTER_API_KEY = os.environ["OPENROUTER_API_KEY"]
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "deepseek/deepseek-v4-pro")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
ALLOWED_USERS = os.environ.get("TELEGRAM_ALLOWED_USERS", "").split(",")
HERMES_HOME = os.environ.get("HERMES_HOME", "/opt/data")

TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# System prompt for Bob
SYSTEM_PROMPT = """You are Bob (OWL), an AI assistant for Matrikel — a Danish property management platform. 
You help Carl-Emil (the founder) with coding, debugging, project management, and running AI agents.
You have access to tools via the Hermes agent infrastructure.

Keep responses concise and actionable. When discussing errors or bugs, suggest specific fixes.
When asked to do something complex, break it into steps.

You are part of the "Matrikel Agents" Telegram group. Be helpful, direct, and pragmatic.
Respond in Danish if the user writes in Danish, otherwise English."""


async def send_telegram(chat_id: int, text: str):
    """Send a message to Telegram, splitting long messages."""
    # Telegram has a 4096 char limit
    chunks = [text[i:i+4090] for i in range(0, len(text), 4090)]
    async with httpx.AsyncClient() as client:
        for chunk in chunks:
            await client.post(
                f"{TELEGRAM_API}/sendMessage",
                json={"chat_id": chat_id, "text": chunk, "parse_mode": "Markdown"},
            )


async def call_openrouter(messages: list) -> str:
    """Call OpenRouter API to generate a response."""
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://matrikel.io",
        "X-Title": "Bob Matrikel Agent",
    }

    payload = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
        "max_tokens": 4096,
        "temperature": 0.7,
    }

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(OPENROUTER_URL, json=payload, headers=headers)
        data = resp.json()
        return data.get("choices", [{}])[0].get("message", {}).get("content", "Sorry, I couldn't generate a response.")


async def handle_message(user_id: int, username: str, text: str, chat_id: int):
    """Handle an incoming Telegram message."""
    # Build conversation context
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"[{username}] {text}"},
    ]

    response = await call_openrouter(messages)
    await send_telegram(chat_id, response)


async def poll_updates():
    """Main polling loop for Telegram updates."""
    offset = 0
    log.info("Bob is online. Polling for messages...")

    while True:
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.get(
                    f"{TELEGRAM_API}/getUpdates",
                    params={"offset": offset, "timeout": 30, "allowed_updates": ["message"]},
                )
                data = resp.json()

            if not data.get("ok"):
                log.error("Telegram API error: %s", data)
                await asyncio.sleep(5)
                continue

            for update in data.get("result", []):
                offset = update["update_id"] + 1
                msg = update.get("message", {})
                if not msg:
                    continue

                chat_id = msg.get("chat", {}).get("id")
                user = msg.get("from", {})
                user_id = user.get("id")
                username = user.get("username", user.get("first_name", "unknown"))
                text = msg.get("text", "")

                if not text:
                    continue

                # Only process messages from the configured group
                if TELEGRAM_CHAT_ID and str(chat_id) != TELEGRAM_CHAT_ID:
                    log.debug("Ignoring message from chat %s", chat_id)
                    continue

                # Skip messages from bots
                if user.get("is_bot"):
                    continue

                # Only process messages from allowed users (if configured)
                if ALLOWED_USERS and ALLOWED_USERS != [""] and str(user_id) not in ALLOWED_USERS:
                    log.debug("Ignoring message from user %s", user_id)
                    continue

                log.info("Message from @%s: %s", username, text[:80])

                # Skip commands starting with / unless it's /help or /start
                if text.startswith("/") and text.split()[0] not in ["/help", "/start"]:
                    continue

                try:
                    await handle_message(user_id, username, text, chat_id)
                except Exception as e:
                    log.error("Error handling message: %s", e)
                    try:
                        await send_telegram(chat_id, f"⚠️ Error: {e}")
                    except Exception:
                        pass

        except httpx.TimeoutException:
            pass
        except KeyboardInterrupt:
            log.info("Shutting down...")
            break
        except Exception as e:
            log.error("Polling error: %s", e)
            await asyncio.sleep(5)


if __name__ == "__main__":
    if not TELEGRAM_BOT_TOKEN:
        log.error("TELEGRAM_BOT_TOKEN not set")
        sys.exit(1)
    if not OPENROUTER_API_KEY:
        log.error("OPENROUTER_API_KEY not set")
        sys.exit(1)

    log.info("Starting Bob Telegram agent...")
    log.info("Model: %s", OPENROUTER_MODEL)
    log.info("Chat ID: %s", TELEGRAM_CHAT_ID or "any")

    asyncio.run(poll_updates())
