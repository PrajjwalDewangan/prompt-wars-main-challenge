# YearLens v2 — Evidence-Grounded Year-in-Review Assistant

**YearLens** ingests whatever you bring from your year — journals (`.md`/`.txt`/paste), calendar exports (`.ics`/`.csv`), expense logs, project logs, and team retrospectives — and turns them into **cited insights**, **interactive Q&A**, **cascading user-challengeable plans**, and a **privacy-verified shareable Story Deck**.

Built with **Python FastAPI + React (Vite + TypeScript + Tailwind + Recharts)** and packaged for **single-container Docker deployment**.

---

## Highlights & Upgrades

### 1. Speed-First GenAI Architecture
- Uses `google-genai` SDK (`client.interactions.create`, `store=False`, structured JSON `response_format`).
- Default fast primary model: **`gemini-3.5-flash-lite`** with instant automatic fallback to `gemini-3.1-flash-lite` → `gemini-4-hydrogen` (short per-model timeout, no 30s+ backoff hangs).
- Sends compact deterministic monthly rollups + high-signal Evidence Atoms instead of raw dumps.
- **Evidence-Hash Caching**: Analysis, Year-Ahead Plan, and Story results are cached by SHA-256 hash of evidence + privacy flags + user overrides (`<50ms` repeat loads).
- **Live SSE Progress Streaming**: `/api/workspaces/{id}/analyze/stream` streams real pipeline stages directly to the UI over `fetch()` with Bearer auth.

### 2. Security & Privacy by Design
- **Hard Deterministic Privacy Gate**: Private evidence atoms and any insights citing them are stripped *before* calling Gemini for story generation.
- **Post-Generation Leak Scanner**: Checks generated stories for exact 3-word phrases or distinctive keyword clusters from private items and outputs a structured **Privacy Exclusion Audit Report**.
- **Owner-Scoped Workspace Auth**: Every `/api/workspaces/*` route enforces HMAC-SHA256 signed Bearer tokens (`yls.*`) and `owner_id` checks (`401` unauthenticated, `403` cross-user). Passwords use `hashlib.scrypt` with per-user salts. Zero-friction **Demo Session** seeds isolated Personal & Team 2026 workspaces per reviewer.
- **Security Headers & Input Caps**: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, upload size caps (`10MB`), and filename sanitization.

### 3. High-Impact Features
1. **LLM Auto-Schema Mapper**: Drop any messy CSV to preview detected date/metric/text/category/private columns with confidence badge before ingesting.
2. **Personal + Team Retro Switcher**: Instant pre-seeded **Personal 2026** and **Team Engineering Retro 2026** years (each with intentional thin/gap months and private entries).
3. **Cascading Challenge → Plan Update**: Reframing/downgrading/dismissing an insight renders a **Before vs. After diff** and automatically flags linked Year-Ahead Plan items for review.
4. **Interactive Visual Analytics (`Recharts`)**: Dual-axis Meeting Load vs. Net Energy chart, Spend by Category bar chart, and clickable Monthly Data Coverage bar.
5. **Full-Screen Animated Story Deck**: Keyboard-navigable (`←`/`→`/`Esc`) presentation mode, Privacy Exclusion Audit Report, plus standalone HTML & Markdown downloads.

---

## Local Development

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate  # On macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env  # Add GEMINI_API_KEY (optional — heuristic mode works without it)
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api` to `http://127.0.0.1:8000`.

---

## Running Automated Tests
```bash
cd backend
pytest -v
```
Tests cover:
- Auth & workspace isolation (`401`, `403` cross-user IDOR protection, token tampering, security headers)
- Multi-format parsers (standard CSV, custom-mapped messy CSV, ICS, Markdown/TXT, `[private]` detection)
- Hard privacy gate & leak scanner (both clean pass and intentional leak detection)
- Monthly analytics rollups, gap detection, evidence hash invalidation & `<50ms` cache hits
- Full end-to-end API flow via FastAPI `TestClient` (including privacy leak assertions)

---

## Single-Container Docker / Render Deploy
```bash
docker build -t yearlens .
docker run -p 8000:8000 -e GEMINI_API_KEY=your_key -e SESSION_SECRET=your_secret yearlens
```
Or push to GitHub and connect via **Render Blueprint** (`render.yaml`).
