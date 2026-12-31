import asyncio

import aiomt as mt
from pytdbot import Client, types
from pytdbot.utils import message_to_html

client = Client(token="TOKEN", api_id=0, api_hash="HASH")
translator = mt.open("en", "ar")


@client.on_message()
async def translate(client: Client, message: types.Message):
    text = message_to_html(message)
    text = await translator.translate(text, html=True)
    await message.reply_text(text, parse_mode="html")


asyncio.run(client.run())
