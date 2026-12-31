"""Translate what you say while you say it: python captions.py en ar

pip install "aiomt[speech]" sounddevice
"""

import asyncio
import sys

import aioasr as asr
import aiomt as mt
import sounddevice

FORMAT = asr.PCMFormat(16_000)


async def microphone():
    loop = asyncio.get_running_loop()
    chunks = asyncio.Queue()

    def heard(data, frames, time, status):
        loop.call_soon_threadsafe(chunks.put_nowait, bytes(data))

    with sounddevice.RawInputStream(
        samplerate=FORMAT.sample_rate,
        channels=1,
        dtype="int16",
        blocksize=1600,  # 100 ms
        callback=heard,
    ):
        # The models are ready and the microphone is on
        print("Listening, press Ctrl+C to stop")
        while True:
            yield await chunks.get()


async def main(source: str, target: str):
    async with asr.open(language=source) as speech, mt.open(source, target) as translator:
        events = speech.stream(microphone(), format=FORMAT)
        async for caption in translator.captions(events):
            # A draft is replaced by the next caption, a final one stays
            print("\r\033[K" + caption.text, end="\n" if caption.final else "", flush=True)


try:
    asyncio.run(main(*sys.argv[1:3]))
except KeyboardInterrupt:  # Ctrl+C
    print()
