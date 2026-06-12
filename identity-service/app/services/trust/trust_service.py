"""
Identity Service — Trust Service Provider
RFC 3161 timestamping and trust chain validation.
"""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from typing import Any

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization

from app.core.config import settings

logger = logging.getLogger(__name__)

# Trusted Root CA fingerprints (SHA-256) — add your trusted roots here
TRUSTED_ROOT_FINGERPRINTS: set[str] = set()


class TrustService:
    """
    Trust Service Provider (TSP) operations:
    - RFC 3161 timestamp token requests
    - Certificate trust chain validation
    - Trusted root management
    """

    # ── RFC 3161 Timestamping ─────────────────────────────────────────────────

    async def get_timestamp(
        self,
        data: bytes,
        tsa_url: str | None = None,
    ) -> dict[str, Any]:
        """
        Request an RFC 3161 timestamp token for the given data.

        Args:
            data: Raw bytes to timestamp (the signature or document hash)
            tsa_url: Override the default TSA URL

        Returns:
            {"timestamp_token": str (base64), "tsa": str, "timestamp": str}
        """
        import base64
        from app.core.exceptions import AppException

        tsa = tsa_url or settings.TSA_URL
        data_hash = hashlib.sha256(data).digest()

        # Build a minimal RFC 3161 TimeStampReq
        # In production: use python-rfc3161ng or asn1crypto
        try:
            from rfc3161ng import make_timestamp_request, get_timestamp
            ts_req = make_timestamp_request(data_hash, algorithm="sha256")

            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(
                    tsa,
                    content=ts_req,
                    headers={"Content-Type": "application/timestamp-query"},
                )
                resp.raise_for_status()

            token = base64.b64encode(resp.content).decode()
            logger.info("Timestamp obtained from %s", tsa)
            return {
                "timestamp_token": token,
                "tsa": tsa,
                "timestamp": datetime.utcnow().isoformat(),
                "data_hash": data_hash.hex(),
            }
        except ImportError:
            # Graceful degradation: return a software timestamp if TSA lib not installed
            logger.warning("rfc3161ng not available, returning software timestamp")
            return {
                "timestamp_token": None,
                "tsa": "software",
                "timestamp": datetime.utcnow().isoformat(),
                "data_hash": data_hash.hex(),
                "note": "Install rfc3161ng for hardware TSA timestamps.",
            }
        except Exception as e:
            logger.error("TSA request failed: %s", e)
            return {
                "timestamp_token": None,
                "tsa": tsa,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            }

    # ── Trust Chain Validation ────────────────────────────────────────────────

    def validate_trust_chain(
        self,
        certificate_pem: str,
        trusted_ca_pems: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Validate a certificate's trust chain.

        Args:
            certificate_pem: The end-entity certificate to validate
            trusted_ca_pems: Optional list of trusted CA certs (PEM)
                             Falls back to platform's own Root CA

        Returns:
            {"valid": bool, "chain_depth": int, "errors": list[str]}
        """
        from app.services.pki.pki_service import pki_service

        errors: list[str] = []

        try:
            cert = x509.load_pem_x509_certificate(certificate_pem.encode())

            # Check expiry
            if datetime.utcnow() > cert.not_valid_after:
                errors.append("Certificate has expired.")

            if datetime.utcnow() < cert.not_valid_before:
                errors.append("Certificate is not yet valid.")

            # Verify against trusted CAs
            trusted_certs = []
            if trusted_ca_pems:
                for pem in trusted_ca_pems:
                    trusted_certs.append(x509.load_pem_x509_certificate(pem.encode()))
            elif pki_service._root_ca:
                trusted_certs.append(pki_service._root_ca)

            chain_valid = False
            for ca_cert in trusted_certs:
                try:
                    # Verify the cert was signed by this CA
                    ca_cert.public_key().verify(
                        cert.signature,
                        cert.tbs_certificate_bytes,
                        cert.signature_hash_algorithm,
                    )
                    chain_valid = True
                    break
                except Exception:
                    continue

            if not chain_valid:
                errors.append("Certificate chain validation failed.")

            return {
                "valid": len(errors) == 0,
                "chain_depth": 1 if chain_valid else 0,
                "subject": cert.subject.rfc4514_string(),
                "serial": format(cert.serial_number, "x"),
                "not_valid_after": cert.not_valid_after.isoformat(),
                "errors": errors,
            }

        except Exception as e:
            return {"valid": False, "errors": [str(e)]}

    def get_trusted_roots(self) -> list[dict[str, Any]]:
        """Return metadata about the platform's trusted CA roots."""
        from app.services.pki.pki_service import pki_service

        roots = []
        if pki_service._root_ca:
            ca = pki_service._root_ca
            roots.append({
                "subject": ca.subject.rfc4514_string(),
                "serial": format(ca.serial_number, "x"),
                "not_valid_after": ca.not_valid_after.isoformat(),
                "fingerprint": ca.fingerprint(hashes.SHA256()).hex(),
            })
        return roots


trust_service = TrustService()
