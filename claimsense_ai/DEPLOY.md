# Deploying ClaimSense AI

Choose one option. All three use the same code and the same `GEMINI_API_KEY`.

## Option A: Docker (any server, VM or laptop)

Requires Docker Desktop or Docker Engine with Compose.

```bash
cp .env.example .env          # then set GEMINI_API_KEY
docker compose up --build -d
```

Open http://localhost:8501. Logs: `docker compose logs -f`. Stop: `docker compose down`.

Build and run without Compose:

```bash
docker build -t claimsense-ai .
docker run -d -p 8501:8501 -e GEMINI_API_KEY=your_key --name claimsense claimsense-ai
```

The image installs Tesseract OCR, runs as a non-root user, and includes a health check on `/_stcore/health`.
Secrets are never baked into the image (`.env` and `secrets.toml` are excluded by `.dockerignore`).

## Option B: Streamlit Community Cloud (free, fastest)

1. Push the project to a GitHub repository. Make sure `.env` is not committed.
2. Go to https://share.streamlit.io, choose **New app**, select the repository, branch, and `app.py` as the entry point.
3. Open **Advanced settings → Secrets** and paste:
   ```toml
   GEMINI_API_KEY = "your_real_key"
   GEMINI_MODEL = "gemini-2.5-flash"
   ```
4. Deploy. `packages.txt` installs Tesseract automatically, and `.python-version` selects Python 3.12.

## Option C: Render or Railway (container hosting)

1. Push the repository to GitHub.
2. **Render:** New → Web Service → connect the repo. Runtime: Docker. Add environment variable `GEMINI_API_KEY`. The app reads the `PORT` variable that Render sets.
   **Railway:** New Project → Deploy from GitHub repo. It detects the Dockerfile. Add `GEMINI_API_KEY` under Variables.
3. Deploy and open the generated URL.

## Production checklist

- Keep the API key in platform secrets, never in source control.
- Set a spending limit or quota on the Google AI Studio key.
- Uploaded documents are held in memory for the session only. Add a database if records must persist.
- Synthetic data is for demonstration. Do not process real patient data without HIPAA-compliant hosting, access controls, and a signed BAA with your cloud provider.
