"""A bot that listens to English voice messages and answers with what they say in Arabic.

pip install "aiomt[speech]"
pip install --pre "pytdbot[tdjson]"
"""

import asyncio

import aioasr as asr
import aiomt as mt
from pytdbot import Client, types

client = Client(
    token="TOKEN",  # Your bot token from @BotFather
    api_id=0,  # From https://my.telegram.org/apps
    api_hash="API_HASH",
    files_directory="BotDB",  # Path where to store TDLib files
    database_encryption_key="1234voicebot$",
)

# Loaded once, with the first voice message, and shared by all chats
speech = asr.open(language="en", workers=2)
translator = mt.open("en", "ar")


@client.on_message()
async def interpret(c: Client, message: types.Message):
    if not isinstance(message.content, types.MessageVoiceNote):
        return

    async with message.action("typing"):
        file = await message.download()
        if not file:  # An error from Telegram
            return
        talk = await translator.subtitles(await speech.recognize(file.path))

    await message.reply_text(talk.text[:4096] or "I can't hear anyone in there 🤔")


asyncio.run(client.run())
