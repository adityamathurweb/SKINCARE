# Skinsync — Skincare Ingredient Checker

Skinsync is a lightweight web app that analyzes skincare product ingredient lists against a user's skin type using AI via [OpenRouter](https://openrouter.ai/). Paste any full ingredient list (for example, copied from [INCIDecoder](https://incidecoder.com/)), choose your skin profile, and get a categorized breakdown of ingredients marked **good**, **use with caution**, or **avoid**.

> **Disclaimer:** Skinsync is for informational purposes only and is not a substitute for professional dermatological advice.

---

## Features

- **Skin Profile Selection:** Choose from 5 preset skin types (*Oily, Dry, Combination, Sensitive, Normal*) or enter a custom skin profile.
- **Full-List Analysis:** Requests a per-ingredient evaluation from the LLM along with an overall verdict (*Suitable*, *Use with caution*, or *Not recommended*).
- **Categorized Results UI:** Displays summary counts and grouped ingredient pills (*Avoid*, *Caution*, *Good*) with short explanations.
- **Model Fallback Chain:** Automatically tries backup OpenRouter models if the primary model rate-limits (`429`) or fails to return completions.
- **Minimal Footprint:** Two-file codebase — a single-file frontend (`index.html`) served directly by a FastAPI backend (`main.py`).

---

## Architecture

Skinsync uses a simple **single-server monolithic architecture** where FastAPI serves both the static UI and the AI proxy endpoint. There is no database, build step, or client-side framework; all session state lives in browser memory.

### High-Level System Architecture

```mermaid
flowchart LR
    User["User Browser"]
    subgraph App["FastAPI Server (main.py)"]
        Serve["GET /<br/>Serves index.html"]
        API["POST /api/analyze<br/>Proxy & Fallback Loop"]
        Env["Environment Config<br/>OPENROUTER_API_KEY"]
    end
    OR["OpenRouter API<br/>/api/v1/chat/completions"]
    Models["Fallback Model Chain<br/>1. gemma-4-26b-a4b-it:free<br/>2. openrouter/auto<br/>3. llama-4-scout:free<br/>4. mistral-small-3.2-24b-instruct:free<br/>5. gemma-3-27b-it:free"]

    User -->|"Loads UI"| Serve
    User -->|"Sends prompt JSON"| API
    Env -.->|"Bearer Token"| API
    API -->|"HTTPS POST (60s timeout)"| OR
    OR --> Models
    Models -->|"JSON completion"| OR
    OR -->|"Completion text"| API
    API -->|"Normalized response"| User
```

### Request Flow

```mermaid
sequenceDiagram
    actor U as User
    participant FE as Frontend (index.html)
    participant BE as Backend (main.py)
    participant OR as OpenRouter API

    U->>FE: Select skin type & paste ingredients
    FE->>FE: Build analysis prompt
    FE->>BE: POST /api/analyze { model, max_tokens, messages }
    loop For each model in MODELS
        BE->>OR: POST /api/v1/chat/completions (Bearer OPENROUTER_API_KEY)
        alt HTTP 429 or missing "choices"
            OR-->>BE: Error / rate limit
            BE->>BE: Record last_error & try next model
        else Valid response
            OR-->>BE: { choices: [{ message: { content } }], model }
            BE-->>FE: { content: [{ type: "text", text }] }
        end
    end
    FE->>FE: Extract & parse JSON block from response text
    FE-->>U: Render overall verdict, counts & categorized ingredients
```

### Component Breakdown

| File | Responsibility |
| --- | --- |
| `main.py` | FastAPI server with two routes: `GET /` (serves `index.html`) and `POST /api/analyze` (forwards chat completion requests to OpenRouter with sequential model fallback). Reads `OPENROUTER_API_KEY` from environment variables (with optional `python-dotenv` support). |
| `index.html` | Self-contained HTML/CSS/JS single-page app with 5 view states (`welcome`, `skin`, `ingredients`, `loading`, `results`). Handles skin selection, prompt construction, `fetch("/api/analyze")`, JSON extraction from the LLM reply, and rendering the report. |

---

## Project Structure

```text
skinwow/
├── index.html         # Frontend UI, styles, and client-side logic
├── main.py            # FastAPI server and OpenRouter proxy
└── README.md          # Project documentation
└── requirments.txt    # Required Python Modules
```

---

## API Reference

### `GET /`
Returns `index.html` as `text/html`.

### `POST /api/analyze`
Forwards chat messages to OpenRouter using the configured `MODELS` fallback list.

**Request Body**
```json
{
  "max_tokens": 4000,
  "messages": [
    {
      "role": "user",
      "content": "..."
    }
  ]
}
```
> Note: The backend currently ignores any client-supplied `model` field and iterates through its own `MODELS` list in order. `max_tokens` defaults to `1000` if omitted.

**Success Response (`200 OK`)**
```json
{
  "content": [
    {
      "type": "text",
      "text": "{\"overall\": \"Suitable\", \"overallReason\": \"...\", \"ingredients\": [...]}"
    }
  ]
}
```

**Error Response (`500 Internal Server Error`)**
```json
{
  "error": "Error message or timeout"
}
```

---

## Local Setup

### Prerequisites
- Python 3.9+
- An [OpenRouter](https://openrouter.ai/) API key

### Installation & Run

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd skinwow
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv
   # Windows (PowerShell)
   .venv\Scripts\Activate.ps1
   # macOS / Linux
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install fastapi uvicorn httpx python-dotenv
   ```

4. **Configure your API key**

   Create a `.env` file in the project root (do **not** commit this file):
   ```env
   OPENROUTER_API_KEY=your_openrouter_api_key_here
   ```
   Alternatively, export `OPENROUTER_API_KEY` directly in your shell or hosting platform dashboard (such as Render).

5. **Start the server**
   ```bash
   python main.py
   ```
   Open [http://127.0.0.1:8080](http://127.0.0.1:8080) in your browser.

---

## Production & Security Notes

Before deploying publicly:
- Never commit `.env` files or API keys to GitHub — add `.env` to a `.gitignore` file.
- Restrict CORS origins in `main.py` instead of using `allow_origins=["*"]`.
- Build prompts server-side from validated `skin_type` and `ingredients` fields, cap `max_tokens`, and add rate limiting to prevent abuse of your OpenRouter quota.
- Render all user-supplied and LLM-generated strings safely with `textContent` / escaping rather than `innerHTML` to prevent XSS.
- Set spending limits on your OpenRouter API key, especially while `openrouter/auto` is included in the fallback list.

---

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, HTTPX, python-dotenv (optional)
- **Frontend:** Vanilla HTML, CSS, JavaScript, Google Fonts (`Playfair Display`, `DM Sans`)
- **AI Gateway:** OpenRouter Chat Completions API
- **Ingredient Reference:** INCIDecoder (manual copy-paste workflow; no external scraping/API integration)
