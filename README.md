# 🎅 Secret Santa Generator

A lightweight web application for family Secret Santa built with **Python (Flask)**, **Neon (PostgreSQL)**, and **Render**. It combines a fast backtracking solver with a blind admin panel, live combination analysis, and individual magic links.

---

## ✨ Features

* **Blind Admin Panel (`/admin`):** The current year's draw is intentionally served without target names from the backend—so you can participate yourself without spoiling your own match.
* **Two Synchronized Configuration Modes:**
  * **Visual Matrix:** Add participants and toggle exclusions by clicking name pills.
  * **JSON Editor:** Edit and validate rules directly in `{"Name": ["Excluded1", ...]}` format with line numbers and auto-formatting.
* **Interactive Constraint Graph:** Live directed graph visualization (`vis-network`) with a toggle between **Exclusions (red/amber)** and **Valid Draws (green)**, highlighting dead-ends (`0 valid`).
* **Exact Outcome Counting & Secrecy Check:** Uses Ryser's algorithm to compute the exact number of valid combinations (up to 20 participants) and warns if overly tight rules force someone into a 100% deterministic match.
* **Multi-Year Management:**
  * Saves configurations per year and automatically pre-fills new years from the most recent configuration.
  * Optional checkbox to exclude the previous year's match.
  * Past years (`< current year`) can be revealed in the admin table, while the current year remains strictly blind.
* **Magic Links & Read Receipts (`/wichtel/<token>`):**
  * Mobile-friendly reveal page with a tap-to-reveal button to prevent accidental screen peeking.
  * Tracks when and how many times each family member has opened their link.
* **Customizable Message Template:** Editable invite message with placeholders (`{{name}}`, `{{year}}`, `{{link}}`), live preview, and a one-click *Copy Message* button.

---

## 📁 Project Structure

```text
secret-santa/
├── pyproject.toml          # Project & dependency definition (uv)
├── uv.lock                 # Reproducible lockfile
├── .python-version         # Python version
├── app.py                  # Flask server, database models & routes
├── solver.py               # Backtracking solver & Ryser combination analysis
└── templates/
    ├── login.html          # Admin login
    ├── admin.html          # Configuration, graph, draw & link tracker
    └── reveal.html         # Personal Secret Santa reveal page
```

---

## 🚀 Local Setup with `uv`

1. **Install dependencies:**

   ```bash
   uv sync
   ```

2. **Create environment variables:**
   Create a `.env` file in the project root (do not commit this file to Git):

   ```env
   DATABASE_URL=postgresql://user:password@ep-xyz.eu-central-1.aws.neon.tech/neondb?sslmode=require
   ADMIN_PASSWORD=your-strong-password
   FLASK_SECRET_KEY=long-random-session-secret
   ```

   *(You can generate a random `FLASK_SECRET_KEY` with `uv run python -c "import secrets; print(secrets.token_hex(32))"`.)*

3. **Start the development server:**

   ```bash
   uv run --env-file .env flask --app app run --debug
   ```

   Open `http://127.0.0.1:5000/admin` in your browser. All database tables (`year_configs`, `assignments`, `app_settings`) are created automatically in Neon on first startup.

---

## 🔐 Environment Variables

| Variable | Description | Example |
| :--- | :--- | :--- |
| `DATABASE_URL` | PostgreSQL connection string from your Neon dashboard | `postgresql://user:pass@host/db?sslmode=require` |
| `ADMIN_PASSWORD` | Password required to log into `/admin` | `SecretSanta2026!` |
| `FLASK_SECRET_KEY` | Secret key used to sign admin session cookies | `9f8e7d6c5b4a...` (64-char hex string) |

---

## ☁️ Deployment on Render & Neon

1. **Set up Neon Database:**
   * Create a project in [Neon](https://neon.tech) and copy the PostgreSQL connection string under **Connect**.
2. **Push to Git:**
   * Push all project files including `pyproject.toml` and `uv.lock` to a GitHub/GitLab repository.
3. **Create a Web Service on Render:**
   * **Runtime:** `Python 3`
   * **Build Command:** `uv sync --locked`
   * **Start Command:** `uv run gunicorn app:app`
   * **Environment Variables:** Add `DATABASE_URL`, `ADMIN_PASSWORD`, and `FLASK_SECRET_KEY`.

> **Free-Tier Note:** Render puts free web services to sleep after 15 minutes of inactivity. The first request after sleep takes ~30–50 seconds to wake up; subsequent requests respond immediately.

---

## 🧩 Example JSON Configuration

Each key is a giver (Santa), and the array lists everyone that person **cannot** draw (self-exclusions are enforced automatically by the solver):

```json
{
  "Anna": ["Lukas"],
  "Lukas": ["Anna"],
  "Maria": ["Thomas"],
  "Thomas": ["Maria"],
  "Grandma": []
}
```
