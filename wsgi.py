"""
wsgi.py: the entry point a web host (PythonAnywhere) uses to start Izenthri.

On PythonAnywhere: Web tab -> WSGI configuration file -> replace its contents with:

    import sys
    path = "/home/YOUR_USERNAME/izenthri"
    if path not in sys.path:
        sys.path.insert(0, path)
    from wsgi import application

On your own laptop you don't need this file: just run  python app.py
"""

import os

from dotenv import load_dotenv

# Load the server's .env (secret key, passwords, API key) from the project folder
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

from app import app as application   # noqa: E402  (the host looks for a variable named "application")
