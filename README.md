# RobloxAI — Backend MVP scaffold

This is the first backend slice for the local Roblox Studio AI assistant.
It uses FastAPI to call the existing Ollama service and `gpt-oss:20b`.

**Important:** this version never modifies Roblox Studio. It returns proposed
actions only; an approval UI and a Studio-side executor will be implemented later.

## 1. Prerequisites

- Windows 10/11
- Python 3.11 or newer
- Ollama installed and running
- `gpt-oss:20b` available locally

Check Ollama from PowerShell:

```powershell
ollama ps
Invoke-RestMethod http://localhost:11434/api/tags
```

## 2. Install

Open PowerShell:

```powershell
cd C:\Users\Admin\Documents\RobloxAI\server
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` only if your Ollama address or model name differs.

## 3. Run

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000/docs` in your browser.

## 4. Test health endpoints

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod http://127.0.0.1:8000/api/health/ollama
```

## 5. Test chat

```powershell
$body = @{
    message = "Explain how a Roblox ModuleScript differs from a Script."
    project_context = ""
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/chat" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body `
    -TimeoutSec 240
```

The response contains `reply`, `actions`, `requires_approval`, `model`, and
`elapsed_ms`. All proposed actions are inert data at this stage.

## Current API

- `GET /` — backend info
- `GET /api/health` — backend process health
- `GET /api/health/ollama` — Ollama connectivity/model availability
- `POST /api/chat` — local model chat with JSON response format
- `GET /docs` — interactive API documentation

## Next milestones

1. Test this backend on the user's machine.
2. Add conversation/session management and bounded project context.
3. Build the Roblox Studio dock widget.
4. Implement a strict action schema, preview/approval, and rollback.
5. Add Studio output capture and test/repair loop.
