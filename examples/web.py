"""A web server that sends a translation word by word.

pip install aiomt fastapi uvicorn
uvicorn web:app
curl -N localhost:8000/translate -d '{"text": "Good morning!", "source": "en", "target": "ar"}' \
    -H 'Content-Type: application/json'
"""

from contextlib import asynccontextmanager

import aiomt as mt
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

translator = mt.open(max_loaded=12)  # Keep the languages in memory that people use now


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with translator:
        yield


app = FastAPI(lifespan=lifespan)


class Request(BaseModel):
    text: str = Field(max_length=20_000)
    source: str
    target: str


@app.post("/translate")
async def translate(request: Request):
    try:
        updates = translator.stream(request.text, request.source, request.target)
    except mt.LanguageError as error:
        raise HTTPException(400, str(error)) from error

    async def words():
        async with updates:  # Stops the work when the visitor leaves
            async for update in updates:
                yield update.added

    return StreamingResponse(words(), media_type="text/plain; charset=utf-8")
