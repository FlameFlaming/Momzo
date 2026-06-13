"""
Telegram Channel File Forwarder
Monitors a channel for new file posts and forwards the file content
as a text message to a specified user/chat.

Setup:
    pip install telethon python-dotenv
"""

import asyncio
import os
from telethon import TelegramClient, events
from telethon.tl.types import MessageMediaDocument
from telethon.tl.functions.contacts import ResolvePhoneRequest
from dotenv import load_dotenv

load_dotenv()

# ── Configuration ────────────────────────────────────────────────
API_ID       = int(os.environ["API_ID"])
API_HASH     = os.environ["API_HASH"]
PHONE        = os.environ["PHONE"]
SOURCE_CHAT  = int(os.environ["SOURCE_CHAT"])
DEST_CHAT    = int(os.environ["DEST_CHAT"])
SESSION_NAME = "forwarder_session"
# ────────────────────────────────────────────────────────────────

client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
dest_entity = None   # resolved at startup


async def resolve_dest():
    """Resolve the destination user entity once at startup."""
    global dest_entity
    try:
        # Works if they're in your contacts or you've chatted before
        dest_entity = await client.get_entity(DEST_CHAT)
        print(f"✅  Destination resolved: {dest_entity.first_name} (id={DEST_CHAT})")
    except ValueError:
        # Fallback: get full input peer via get_input_entity workaround
        # Send a silent self-message first so Telegram caches the peer
        print("⚠️  User not cached — attempting peer resolution via dialogs …")
        async for dialog in client.iter_dialogs():
            if dialog.entity.id == DEST_CHAT:
                dest_entity = dialog.entity
                print(f"✅  Resolved via dialogs: {dest_entity.first_name}")
                return
        raise ValueError(
            f"Could not resolve user {DEST_CHAT}. "
            "Make sure your account has exchanged at least one message with that user."
        )


async def forward_file_content(message):
    """Extract text from a file and send it to dest_entity."""
    if dest_entity is None:
        print("❌  Destination entity not resolved, skipping.")
        return

    raw = await client.download_media(message, file=bytes)
    if raw is None:
        return

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")

    CHUNK = 4096
    parts = [text[i : i + CHUNK] for i in range(0, len(text), CHUNK)]

    for idx, part in enumerate(parts, 1):
        await client.send_message(dest_entity, part)
        await asyncio.sleep(0.5)

    print(f"✅  Forwarded {len(parts)} message(s) to {DEST_CHAT}")


@client.on(events.NewMessage(chats=SOURCE_CHAT))
async def on_new_message(event):
    msg = event.message
    if msg.media and isinstance(msg.media, MessageMediaDocument):
        print(f"📁  New file detected (msg_id={msg.id})")
        await forward_file_content(msg)


async def main():
    print("🔐  Connecting …")
    await client.start(phone=PHONE)
    me = await client.get_me()
    print(f"👤  Logged in as: {me.first_name}")

    await resolve_dest()

    print(f"👁  Watching channel  : {SOURCE_CHAT}")
    print(f"📤  Forwarding to     : {DEST_CHAT}")
    print("⏳  Listening for new file posts … (Ctrl-C to stop)\n")
    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
