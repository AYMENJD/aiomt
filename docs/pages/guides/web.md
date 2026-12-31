---
description: A web server that translates for the visitors of a page and sends the words while they are made, with FastAPI and aiomt.
---

# Web server

This server translates what visitors type and sends the words while they are made. It uses [FastAPI](https://fastapi.tiangolo.com), and there are two files.

```bash
pip install fastapi uvicorn
```

## The server

`server.py`:

```python
from contextlib import asynccontextmanager

import aiomt as mt
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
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


@app.get("/")
async def page():
    return FileResponse("page.html")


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
```

The model is loaded once, when the server starts. All visitors share it.

## The page

`page.html`:

```html
<!doctype html>
<meta charset="utf-8">
<title>Translate</title>
<textarea id="text" rows="6" cols="60">Good morning! How did you sleep?</textarea>
<p><button id="go">Translate into Arabic</button></p>
<p id="result" dir="auto" style="white-space: pre-wrap"></p>

<script type="module">
  const text = document.getElementById("text");
  const result = document.getElementById("result");
  let running;

  document.getElementById("go").onclick = async () => {
    running?.abort(); // The server stops the old translation
    running = new AbortController();
    result.textContent = "";

    const response = await fetch("translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text.value, source: "en", target: "ar" }),
      signal: running.signal,
    });
    const words = response.body.pipeThrough(new TextDecoderStream());
    for await (const part of words) result.append(part);
  };
</script>
```

Start it and open <http://localhost:8000>:

```bash
uvicorn server:app
```

## Before you publish it

- **Limit the length and the number of texts.** The example refuses texts over 20,000 characters. [Many texts](many-texts.md#a-limit) shows how to limit how many run at once.
- **Use one process.** Each worker of uvicorn loads its own model. One process already uses all processors.
- **Download the languages first.** Otherwise the first visitor waits for the download. If you offer all languages, `aiomt download` with the ones that people use most is a good start.
- **Show the text as text.** With `html=True` the tags of the visitor come back in the translation. Clean them before they get into a page.
