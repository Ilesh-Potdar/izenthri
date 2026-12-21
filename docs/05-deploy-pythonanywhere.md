# Putting Izenthri on the web (PythonAnywhere, free)

After these steps Izenthri runs at **https://YOUR_PYTHONANYWHERE_USERNAME.pythonanywhere.com** and anyone can sign up.
It takes about 20 minutes. You only need a browser.

> **Why PythonAnywhere?** It's free, made for Python/Flask, gives you https, and keeps the SQLite database
> between restarts, so users' data is safe. On the free plan you must click **"Run until 3 months from today"**
> on the Web tab at least once every 3 months, or the site is paused.

---

## 1. Create the account (one-time)

1. Go to https://www.pythonanywhere.com → **Pricing & signup** → **Create a Beginner account** (free).
2. Your username becomes your web address, e.g. `izenthri` → `izenthri.pythonanywhere.com`.
   (Pick something short; it can't be changed later.)

## 2. Download the code from GitHub

1. In PythonAnywhere open **Consoles → Bash**.
2. Run (the repository is public, so **no username or password is needed**):

```bash
git clone https://github.com/Ilesh-Potdar/izenthri.git
cd izenthri
```

If it asks for a username/password, the address has a typo: press `Ctrl + C` and copy it again exactly.

## 3. Install the libraries

```bash
mkvirtualenv izenthri-venv --python=python3.12
pip install -r requirements.txt
```

(`mkvirtualenv` creates and activates the environment. Next time, run `workon izenthri-venv`.)

## 4. Create the server's secret settings (.env)

Paste this **one line**. It writes `.env` with a new random secret key and new random passwords:

```bash
python -c "import secrets; open('.env','w').write(f'IZENTHRI_ENV=production\nSECRET_KEY={secrets.token_hex(32)}\nADMIN_PASSWORD=admin-{secrets.token_hex(6)}\nDEMO_PASSWORD=demo-{secrets.token_hex(4)}\nGEMINI_API_KEY=\nGEMINI_MODEL=gemini-3.5-flash-lite\nGOOGLE_CLIENT_SECRET_FILE=client_secret.json\n')"
```

See the passwords it made (keep them safe; never post them online):

```bash
grep PASSWORD .env
```

To add a Gemini key (optional), run `nano .env` and paste it after `GEMINI_API_KEY=`.
The file then contains:

| Setting | Value |
|---|---|
| `IZENTHRI_ENV` | `production` |
| `SECRET_KEY` | the long random text printed by the command above |
| `ADMIN_PASSWORD` | a strong password **different from your laptop's** |
| `DEMO_PASSWORD` | a password for the demo accounts (only if you load demo data) |
| `GEMINI_API_KEY` | your Gemini key (optional) |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` |

Save with `Ctrl + O`, Enter, then exit with `Ctrl + X`.
**Never** put this file on GitHub (it's already in `.gitignore`).

## 5. Create the database

Choose **one**:

```bash
python database.py         # empty site: only the admin account
```

```bash
python seed_demo.py        # site WITH the demo and test-scenario accounts (good for the viva)
```

> Always create `.env` (step 4) **before** this step. The accounts get the passwords that are in `.env`
> at this moment. If you change `.env` later, run this step again.

**Logging in to the demo accounts:** every demo and scenario email uses the **same** password, the value after
`DEMO_PASSWORD=` in `.env`. The admin (`admin@izenthri.local`) uses the value after `ADMIN_PASSWORD=`.
List all emails with:

```bash
python -c "import sqlite3; [print(r[0]) for r in sqlite3.connect('izenthri.db').execute('select email from users')]"
```

## 6. Create the web app

1. Open the **Web** tab → **Add a new web app** → **Next**.
2. Choose **Manual configuration** (not "Flask") → **Python 3.12** → **Next**.
3. On the Web tab, set:
   - **Source code:** `/home/YOUR_PYTHONANYWHERE_USERNAME/izenthri`
   - **Working directory:** `/home/YOUR_PYTHONANYWHERE_USERNAME/izenthri`
   - **Virtualenv:** `/home/YOUR_PYTHONANYWHERE_USERNAME/.virtualenvs/izenthri-venv`
4. Click the **WSGI configuration file** link, delete everything in it, and paste:

```python
import sys
path = "/home/YOUR_PYTHONANYWHERE_USERNAME/izenthri"
if path not in sys.path:
    sys.path.insert(0, path)
from wsgi import application
```

5. Save. In **Static files**, add one row: URL `/static/`, Directory `/home/YOUR_PYTHONANYWHERE_USERNAME/izenthri/static`.
6. Turn on **Force HTTPS**.
7. Press the green **Reload** button.

Open **https://YOUR_PYTHONANYWHERE_USERNAME.pythonanywhere.com**. Izenthri is live.

---

## Updating the website after changing the code

On your laptop, commit and push to GitHub. Then in a PythonAnywhere Bash console:

```bash
cd ~/izenthri && git pull && workon izenthri-venv && pip install -r requirements.txt
```

Then press **Reload** on the Web tab. (Your database and `.env` are not touched by `git pull`.)

## If something goes wrong

- **Error page or "Something went wrong":** Web tab → **Error log** (bottom of the page). The last lines tell you what failed.
- **"Set a long random SECRET_KEY":** step 4 was skipped, or `IZENTHRI_ENV=production` is set without a `SECRET_KEY`.
- **AI text looks generic:** free PythonAnywhere accounts can only reach approved websites. If Google's AI
  address is blocked, Izenthri automatically uses its built-in text. Everything else still works.
- **Google Calendar:** add `https://YOUR_USERNAME.pythonanywhere.com/calendar/callback` as an authorised
  redirect URI in Google Cloud Console and upload `client_secret.json` (never to GitHub).

## Privacy checklist before sharing the link

- [ ] `IZENTHRI_ENV=production` and a new random `SECRET_KEY`
- [ ] A new, strong `ADMIN_PASSWORD` (not the one from your laptop)
- [ ] Tell users it is a student project and a well-being tool, not a medical service
- [ ] Only the admin sees aggregate data; individual answers are never shown to anyone else
