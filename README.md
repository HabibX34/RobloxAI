> **Step 18.5 reference:** [Architecture, offline validation history, safety boundaries, and next stages](docs/STEP18/18.5/README.md). This reference distinguishes tested offline models from unverified live Roblox Studio behavior.

[Documentation index and issue archive](docs/README.md)

# RobloxAI — Backend MVP scaffold


## 1. Prerequisites

- Windows 10/11
- Python 3.11 or newer
- Ollama installed and running
- at least one model available locally

Check Ollama from PowerShell:

```powershell
ollama ps
Invoke-RestMethod http://localhost:11434/api/tags
```

## 2. Install

Open PowerShell:

```powershell
cd \server
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` only if your Ollama address or model name differs.

## 3. Run


Open `http://127.0.0.1:8000/docs` in your browser.

## 4. Test health endpoints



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


## Current API


## Next milestones

