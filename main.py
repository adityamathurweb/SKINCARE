import os
import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # On Render, env vars are set via dashboard — dotenv not needed
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
MODELS = [
    "google/gemma-4-26b-a4b-it:free",
    "openrouter/auto",
    "meta-llama/llama-4-scout:free",
    "mistralai/mistral-small-3.2-24b-instruct:free",
    "google/gemma-3-27b-it:free",
]


@app.get("/", response_class=HTMLResponse)
async def serve_html():
    html_path = os.path.join(os.path.dirname(__file__), "index.html")
    with open(html_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.post("/api/analyze")
async def analyze(request: Request):
    try:
        body = await request.json()
        messages = body.get("messages", [])

        last_error = None
        for model in MODELS:
            payload = {
                "model": model,
                "max_tokens": body.get("max_tokens", 1000),
                "messages": messages,
            }

            print(f"\n--- Sending to OpenRouter (model: {model}) ---")

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                        "HTTP-Referer": "*",
                        "X-Title": "Skinsync",
                    },
                    json=payload,
                    timeout=60,
                )

            print(f"    HTTP status: {response.status_code}")
            data = response.json()
            print(f"    Response keys: {list(data.keys())}")

            if response.status_code == 429 or "choices" not in data:
                last_error = data.get("error", {}).get("message", str(data))
                print(f"    Model {model} failed (rate-limit or no choices), trying next...")
                continue

            text = data["choices"][0]["message"]["content"]
            model_used = data.get("model", "unknown")
            print(f"Success! Model: {model_used}")
            print(f"LLM Reply: {text}")
            return JSONResponse(content={"content": [{"type": "text", "text": text}]})

        print(f"All models failed. Last error: {last_error}")
        return JSONResponse(content={"error": last_error or "All models failed"}, status_code=500)

    except httpx.TimeoutException:
        print("Request timed out")
        return JSONResponse(content={"error": "Request timed out"}, status_code=500)

    except Exception as e:
        import traceback
        print("EXCEPTION:", str(e))
        traceback.print_exc()
        return JSONResponse(content={"error": str(e)}, status_code=500)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8080)
