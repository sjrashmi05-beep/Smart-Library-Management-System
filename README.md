# Smart Library – Online Library Management System
Flask + MySQL (SQLAlchemy), Docker, GitHub Actions. Layout: `backend/` (Flask app + models), `frontend/` (templates, CSS), `database/schema.sql`, `tests/`, `.github/workflows/`.

**Demo logins:** admin@library.com / admin123 · librarian@library.com / librarian123 · aarav@student.com / student123

**UI:** split-screen login page and a dashboard with charts, top borrowed books, top rated books and generated book covers (upload a real cover on the Books page to replace a generated one). Chart.js is bundled in `frontend/static/vendor/`, so charts work offline. Swap the login picture by replacing `frontend/static/img/login-library-tree.svg`.

## Run locally (VS Code terminal, no Docker, SQLite)
```bash
python -m venv venv && source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements.txt
python backend/app.py                              # http://localhost:5000
pytest -v
```
## Run with Docker (MySQL in its own container)
```bash
cp .env.example .env      # edit secrets
docker compose up --build # http://localhost:8000
```
## Git / GitHub
```bash
git add . && git commit -m "feat: smart library app" 
git branch -M main && git remote add origin https://github.com/<you>/smart-library.git && git push -u origin main
```
CI runs tests, builds the Docker image and checks the container responds.
## Deploy (Render, free tier)
1. Create a MySQL database (e.g. Aiven/PlanetScale/Railway free MySQL) and copy its URL as `mysql+pymysql://user:pass@host:port/db`.
2. Render → New Web Service → connect your GitHub repo → Runtime: Docker.
3. Environment: `SECRET_KEY` (random), `DATABASE_URL` (above). Render sets `PORT`.
4. Deploy; your live URL is `https://<name>.onrender.com`. Tables and sample data are created on first start.
## Roadmap hooks
QR/barcode issue (use `Book.isbn`), email reminders (`Issue.due` + scheduler), recommendations, e-books, branches (add `branch_id` to `Book`).
