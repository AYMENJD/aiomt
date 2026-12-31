"""A bot between two people: English becomes Arabic, and Arabic becomes English.

pip install aiomt
pip install --pre "pytdbot[tdjson]"
"""

import asyncio
import re

import aiomt as mt
from pytdbot import Client, types
from pytdbot.utils import message_to_html

client = Client(
    token="TOKEN",  # Your bot token from @BotFather
    api_id=0,  # From https://my.telegram.org/apps
    api_hash="API_HASH",
    files_directory="BotDB",  # Path where to store TDLib files
    database_encryption_key="1234translatebot$",
)

# Loaded once, with the first message, and shared by all chats
translator = mt.open()


@client.on_message()
async def translate(c: Client, message: types.Message):
    text = message_to_html(message)  # Bold words, links and spoilers survive
    if not text:
        return

    arabic = re.search("[\u0620-\u064a]", text)
    source, target = ("ar", "en") if arabic else ("en", "ar")
    await message.reply_text(
        await translator.translate(text, source, target, html=True), parse_mode="html"
    )


asyncio.run(client.run())
