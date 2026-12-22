# Deployment Guide

## Option 1: Local Development (Zero External Keys Required)

### Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Default local admin credentials:
- **Email:** `admin@engdociq.local`
- **Password:** `EngDocAdmin!2026`

## Option 3: One-Click Live Demo Link (Render / Railway / Fly.io)

The root [`Dockerfile`](../Dockerfile) uses a multi-stage build to compile `frontend/dist` and serve both the React SPA and FastAPI backend from **one single container URL** with zero CORS configuration.

### Deploy on Render (Free Tier)
1. Repository: `https://github.com/gurusaiss/TraceVault`
2. In Render, choose **New → Blueprint** and select **`gurusaiss/TraceVault`** (uses [`render.yaml`](../render.yaml)).
3. Render automatically:
   - Builds the React frontend + Python/Tesseract backend
   - Generates a random `SECRET_KEY`
   - Enables `DEMO_SEED=true` (auto-loads 6 sample engineering documents on boot if DB is empty)
   - Checks `/api/health`
4. Share the generated `https://tracevault.onrender.com` URL and demo credentials (`admin@tracevault.local` / `TraceVaultDemo!2026`).

> **Important:** Change `SEED_ADMIN_PASSWORD` in your Render dashboard before sending to external clients, and do **not** upload confidential customer files to a public free-tier demo instance.

## Option 2: Docker Compose
```bash
cp .env.example .env
docker compose up --build
```

For production PostgreSQL + pgvector:
```bash
docker compose --profile postgres up --build
```
Set `DATABASE_URL=postgresql+psycopg://engdoc:engdoc@postgres:5432/engdoc` in `.env`.
