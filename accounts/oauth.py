"""Google Sign-In — OAuth 2.0 authorization-code flow.

No third-party auth package: the flow is small, auditable and testable.

  1. google_authorize_url() → redirect the user to Google's consent screen.
  2. Google returns ?code=<auth code>&state=<state> to the callback URL.
  3. google_exchange_code() swaps the code for an access token.
  4. google_fetch_userinfo() reads the verified profile (email, name).

Credentials come from the environment (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET).
Every network failure raises GoogleOAuthError with a user-safe message key,
so views can show a clean bilingual error instead of a traceback.
"""
import urllib.parse

import requests
from django.conf import settings

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

SCOPE = "openid email profile"
_HTTP_TIMEOUT = 10  # seconds — fail fast, never hang a request


class GoogleOAuthError(Exception):
    """Any OAuth failure. `ui_message` is an English key the view translates."""

    def __init__(self, ui_message):
        self.ui_message = ui_message
        super().__init__(ui_message)


def google_configured():
    """True when client credentials exist — templates use this to show the button."""
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def google_authorize_url(redirect_uri, state):
    """Consent-screen URL. `state` is a one-time random value stored in the
    session and verified in the callback (CSRF protection for the flow)."""
    params = urllib.parse.urlencode({
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPE,
        "state": state,
        "access_type": "online",
        "prompt": "select_account",
    })
    return f"{AUTH_URL}?{params}"


def google_exchange_code(code, redirect_uri):
    """Swap the authorization code for an access token."""
    try:
        resp = requests.post(TOKEN_URL, data={
            "code": code,
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }, timeout=_HTTP_TIMEOUT)
    except requests.RequestException:
        raise GoogleOAuthError("Could not reach Google. Please try again.")
    if resp.status_code != 200:
        raise GoogleOAuthError("Google sign-in failed. Please try again.")
    token = resp.json().get("access_token")
    if not token:
        raise GoogleOAuthError("Google sign-in failed. Please try again.")
    return token


def google_fetch_userinfo(access_token):
    """Fetch the OpenID Connect profile: sub, email, email_verified, name, picture."""
    try:
        resp = requests.get(
            USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=_HTTP_TIMEOUT,
        )
    except requests.RequestException:
        raise GoogleOAuthError("Could not reach Google. Please try again.")
    if resp.status_code != 200:
        raise GoogleOAuthError("Google sign-in failed. Please try again.")
    info = resp.json()
    if not info.get("email"):
        raise GoogleOAuthError("Your Google account did not share an email address.")
    return info
