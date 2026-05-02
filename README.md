# Family Tree MVP Demo

A small Python MVP based on the PRD. It keeps phase 1 focused on login/signup,
profiles, dashboard tree view, family-code search, self-join approvals,
duplicate reporting, FAQ, and a separate admin workspace. Face search is
intentionally left for phase 2.

## Database

No database download is required for this demo. It uses SQLite, which is included
with Python. The app creates `family_tree.sqlite3` automatically on first run.

For a production version, PostgreSQL would be the best next database.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

Demo admin login:

- Mobile: `7777777777`
- Password: `Admin@123`

Normal user stress-test login:

- Mobile: `8888888888`
- Password: `Demo@123`

## MVP pages

- Login / signup
- Dashboard with generation-level family tiles
- Family Search to view a family code and request to join
- Profile page with connected-family privacy behavior
- Search by name and exact 10 digit phone number
- Admin workspace for join approvals, family management, node deletion, and duplicate reports
