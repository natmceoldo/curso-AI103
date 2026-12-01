# Curador Musical • Web App (Microsoft Foundry Agent)

Web application to interact with the **Curador Musical e DJ Virtual** agent (instructions in `agentInstructions.md`) hosted on **Microsoft Foundry**.

## Project Structure

```text
aula-10/
├── agentInstructions.md   # Agent persona & curation rules
├── .env                   # Local environment variables (gitignored)
├── .env.example           # Environment variable template
├── requirements.txt       # Python dependencies
├── backend/
│   ├── __init__.py
│   ├── config.py          # Environment & paths configuration
│   ├── agent_service.py   # Microsoft Foundry AIProjectClient wrapper
│   └── main.py            # FastAPI endpoints & static file server
└── frontend/
    ├── index.html         # Semantic HTML5 UI
    ├── css/
    │   └── styles.css     # Studio/vinyl dark theme styles
    └── js/
        └── app.js         # Chat client & markdown renderer
```

## Setup & Run

1. Activate the virtual environment and install dependencies:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Sign in to Azure (required for `DefaultAzureCredential`):

   ```powershell
   az login
   ```

3. Update `.env` with your Microsoft Foundry `PROJECT_ENDPOINT` and `AGENT_NAME`.

4. Start the web application from inside `aula-10`:

   ```powershell
   python -m backend.main
   ```

5. Open `http://127.0.0.1:8000` in your browser.

