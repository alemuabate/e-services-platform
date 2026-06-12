"""
Identity Service — Fayda / eID OIDC Integration Service
Implements OIDC Authorization Code + PKCE flow against the Fayda IDP.
"""
from __future__ import annotations

import base64
import hashlib
import logging
import secrets
import urllib.parse
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

FAYDA_CONFIG_CACHE: dict | None = None


async def _get_oidc_config() -> dict:
    """Fetch and cache the OIDC discovery document."""
    global FAYDA_CONFIG_CACHE
    if FAYDA_CONFIG_CACHE is None:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(settings.FAYDA_OIDC_DISCOVERY_URL)
            resp.raise_for_status()
            FAYDA_CONFIG_CACHE = resp.json()
    return FAYDA_CONFIG_CACHE


def _generate_pkce_pair() -> tuple[str, str]:
    """Generate PKCE code_verifier and code_challenge (S256)."""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).rstrip(b"=").decode()
    return verifier, challenge


class FaydaService:
    """
    OIDC client for the Fayda National Identity Provider.

    Usage:
        svc = FaydaService()
        auth_url, state, verifier = await svc.get_authorization_url()
        # Redirect user to auth_url
        # On callback:
        tokens = await svc.exchange_code_for_token(code, state, verifier)
        userinfo = await svc.get_userinfo(tokens["access_token"])
    """

    async def get_authorization_url(self) -> tuple[str, str, str]:
        """
        Build the Fayda OIDC authorization URL with PKCE.

        Returns:
            (authorization_url, state, code_verifier)
        """
        config = await _get_oidc_config()
        state = secrets.token_urlsafe(32)
        verifier, challenge = _generate_pkce_pair()

        params = {
            "response_type": "code",
            "client_id": settings.FAYDA_CLIENT_ID,
            "redirect_uri": settings.FAYDA_REDIRECT_URI,
            "scope": settings.FAYDA_SCOPES,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }

        auth_url = config["authorization_endpoint"] + "?" + urllib.parse.urlencode(params)
        logger.debug("Fayda auth URL generated, state=%s", state)
        return auth_url, state, verifier

    async def exchange_code_for_token(
        self,
        code: str,
        code_verifier: str,
    ) -> dict[str, Any]:
        """
        Exchange the authorization code for tokens.

        Returns:
            token response (access_token, id_token, refresh_token, expires_in)
        """
        from app.core.exceptions import FaydaIntegrationError

        config = await _get_oidc_config()

        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": settings.FAYDA_REDIRECT_URI,
            "client_id": settings.FAYDA_CLIENT_ID,
            "client_secret": settings.FAYDA_CLIENT_SECRET,
            "code_verifier": code_verifier,
        }

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(config["token_endpoint"], data=data)
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPStatusError as e:
            logger.error("Fayda token exchange failed: %s", e.response.text)
            raise FaydaIntegrationError(f"Token exchange failed: {e.response.status_code}")

    async def get_userinfo(self, access_token: str) -> dict[str, Any]:
        """
        Fetch the authenticated user's identity claims from Fayda.

        Standard claims: sub, name, email, phone_number
        Ethiopian extensions: national_id, gender, date_of_birth, region
        """
        from app.core.exceptions import FaydaIntegrationError

        config = await _get_oidc_config()

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    config["userinfo_endpoint"],
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPStatusError as e:
            logger.error("Fayda userinfo failed: %s", e.response.text)
            raise FaydaIntegrationError("Failed to fetch user identity.")

    async def verify_national_id(self, national_id: str, full_name: str) -> dict[str, Any]:
        """
        Verify a national ID against the Fayda demographic API.
        This is a simplified lookup — real impl requires biometric or OTP confirmation.

        Returns:
            {"verified": bool, "claims": {...}}
        """
        from app.core.exceptions import FaydaIntegrationError

        # In a real deployment, call the MOSIP authentication API
        # For now, implement the MOSIP auth endpoint stub
        logger.info("Verifying national ID: %s", national_id[-4:] + "****")
        try:
            # Placeholder: integrate with actual MOSIP auth API
            return {"verified": True, "national_id": national_id}
        except Exception as e:
            raise FaydaIntegrationError(str(e))
