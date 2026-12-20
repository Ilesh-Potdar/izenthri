"""
calendar_sync.py: adds hobby sessions to the user's Google Calendar.

How Google sign-in (OAuth 2.0) works, in simple words:
  1. We send the user to Google's page: "Izenthri wants to manage your calendar events".
  2. The user says Allow. Google sends them back to /calendar/callback with a one-time code.
  3. We swap that code for a TOKEN (a key that lets us add events to THEIR calendar only).
  4. We store the token in the google_tokens table. We never see their Google password.

Setup (once): create a project in Google Cloud Console, enable the Google Calendar API,
create an OAuth client of type "Web application" with the redirect URI
http://127.0.0.1:8000/calendar/callback, download the JSON file as client_secret.json
into this folder, and add your team's Gmail addresses as "test users".
client_secret.json is in .gitignore: it must never go on GitHub.
"""

import json
import os

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CLIENT_SECRET_FILE = os.path.join(BASE_DIR, os.environ.get("GOOGLE_CLIENT_SECRET_FILE", "client_secret.json"))
SCOPES = ["https://www.googleapis.com/auth/calendar.events"]   # only events, nothing else
TIMEZONE = "Asia/Kolkata"


def is_configured():
    """True if client_secret.json exists (Calendar is optional)."""
    return os.path.exists(CLIENT_SECRET_FILE)


def start_sign_in(redirect_uri):
    """Step 1: build the Google sign-in address.

    Returns (url, state, code_verifier). state and code_verifier must be remembered in the
    session and given back in finish_sign_in(): they prove the reply belongs to this user.
    """
    flow = Flow.from_client_secrets_file(CLIENT_SECRET_FILE, scopes=SCOPES, redirect_uri=redirect_uri)
    url, state = flow.authorization_url(access_type="offline", prompt="consent")
    return url, state, flow.code_verifier


def finish_sign_in(redirect_uri, state, code_verifier, reply_url):
    """Step 3: swap the one-time code for a token. Returns the token as JSON text."""
    flow = Flow.from_client_secrets_file(CLIENT_SECRET_FILE, scopes=SCOPES, state=state,
                                         redirect_uri=redirect_uri)
    flow.code_verifier = code_verifier
    flow.fetch_token(authorization_response=reply_url)
    return flow.credentials.to_json()


def calendar_service(token_json):
    """A connection to the user's calendar. Returns (service, token_json).

    Tokens expire after about an hour; if so we refresh it, and the caller saves the new one.
    """
    creds = Credentials.from_authorized_user_info(json.loads(token_json), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("calendar", "v3", credentials=creds, cache_discovery=False), creds.to_json()


def event_body(hobby_name, session):
    """The event as Google wants it."""
    return {
        "summary": f"Izenthri: {hobby_name}",
        "description": session["plan_text"],
        "start": {"dateTime": f"{session['session_date']}T{session['start_time']}:00", "timeZone": TIMEZONE},
        "end": {"dateTime": f"{session['session_date']}T{session['end_time']}:00", "timeZone": TIMEZONE},
        "reminders": {"useDefault": True},
    }


def create_event(service, hobby_name, session):
    """Add one session to the calendar. Returns Google's event id."""
    event = service.events().insert(calendarId="primary", body=event_body(hobby_name, session)).execute()
    return event["id"]


def delete_event(service, event_id):
    """Remove an event (used when a session is missed and moved)."""
    service.events().delete(calendarId="primary", eventId=event_id).execute()
