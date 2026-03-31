import os
import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = os.getenv("OPENROUTER_API_KEY")

MODEL = "openrouter/auto"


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
        referer = "https://skinsync.app"

        payload = {
            "model": MODEL,
            "max_tokens": body.get("max_tokens", 1000),
            "messages": messages,
        }

        print(f"\n--- Sending to OpenRouter (model: {MODEL}) ---")

        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {API_KEY}",
                    "HTTP-Referer": referer,
                    "X-Title": "Skinsync",
                },
                json=payload,
                timeout=60,
            )

        print(f"    HTTP status: {response.status_code}")
        data = response.json()
        print(f"    Response: {data}")

        if "choices" not in data:
            print(f"❌ Error from OpenRouter: {data}")
            error_msg = data.get("error", {}).get("message", str(data))
            return JSONResponse(content={"error": error_msg}, status_code=500)

        text = data["choices"][0]["message"]["content"]
        model_used = data.get("model", "unknown")
        print(f"✅ Success! Model: {model_used}")

        return JSONResponse(content={
            "content": [{"type": "text", "text": text}]
        })

    except httpx.TimeoutException:
        print("❌ Request timed out")
        return JSONResponse(content={"error": "Request timed out"}, status_code=500)

    except Exception as e:
        import traceback
        print("❌ EXCEPTION:", str(e))
        traceback.print_exc()
        return JSONResponse(content={"error": str(e)}, status_code=500)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, proxy_headers=True, forwarded_allow_ips="*")