"""
Identity Service — PKI Service
X.509 certificate authority hierarchy: Root CA → Issuing CA → End-entity certs.
"""
from __future__ import annotations

import datetime
import logging
import os
from pathlib import Path
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from app.core.config import settings

logger = logging.getLogger(__name__)


def _load_or_generate_key(key_path: str, password: str) -> rsa.RSAPrivateKey:
    """Load an RSA private key from disk, or generate + save a new one."""
    path = Path(key_path)
    if path.exists():
        with path.open("rb") as f:
            return serialization.load_pem_private_key(f.read(), password=password.encode())

    key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        f.write(
            key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.BestAvailableEncryption(password.encode()),
            )
        )
    logger.info("Generated new RSA key at %s", key_path)
    return key


def _load_or_create_root_ca() -> tuple[x509.Certificate, rsa.RSAPrivateKey]:
    """Load or create a self-signed Root CA certificate."""
    key = _load_or_generate_key(settings.PKI_CA_ROOT_KEY_PATH, settings.PKI_CA_KEY_PASSWORD)
    cert_path = Path(settings.PKI_CA_ROOT_PATH)

    if cert_path.exists():
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        return cert, key

    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "ET"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Ethiopian E-Services Authority"),
        x509.NameAttribute(NameOID.COMMON_NAME, "Ethiopian Root CA"),
    ])

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.utcnow())
        .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=365 * 20))
        .add_extension(x509.BasicConstraints(ca=True, path_length=1), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True, content_commitment=True, key_cert_sign=True,
                crl_sign=True, key_encipherment=False, data_encipherment=False,
                key_agreement=False, encipher_only=False, decipher_only=False,
            ),
            critical=True,
        )
        .sign(key, hashes.SHA256())
    )

    cert_path.parent.mkdir(parents=True, exist_ok=True)
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    logger.info("Root CA certificate created at %s", cert_path)
    return cert, key


class PKIService:
    """
    PKI service managing the CA hierarchy and certificate lifecycle.
    """

    def __init__(self):
        self._root_ca: x509.Certificate | None = None
        self._root_key: rsa.RSAPrivateKey | None = None
        self._issuing_ca: x509.Certificate | None = None
        self._issuing_key: rsa.RSAPrivateKey | None = None

    def initialize(self) -> None:
        """Load or create the CA hierarchy on startup."""
        try:
            self._root_ca, self._root_key = _load_or_create_root_ca()
            logger.info("PKI initialised. Root CA serial: %s", self._root_ca.serial_number)
        except Exception as e:
            logger.error("PKI initialisation failed: %s", e)

    def issue_certificate(
        self,
        user_id: str,
        email: str,
        full_name: str,
        validity_days: int = 365,
    ) -> dict[str, Any]:
        """
        Issue a personal end-entity certificate for a user.

        Returns:
            {
                "certificate_pem": str,
                "serial_number": str,
                "not_valid_before": str,
                "not_valid_after": str,
            }
        """
        from app.core.exceptions import PKIError

        if self._root_ca is None or self._root_key is None:
            raise PKIError("PKI not initialised.")

        # Generate a new key pair for the end-entity
        user_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

        subject = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "ET"),
            x509.NameAttribute(NameOID.COMMON_NAME, full_name),
            x509.NameAttribute(NameOID.EMAIL_ADDRESS, email),
        ])

        now = datetime.datetime.utcnow()
        not_after = now + datetime.timedelta(days=validity_days)

        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(self._root_ca.subject)
            .public_key(user_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now)
            .not_valid_after(not_after)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(
                x509.SubjectAlternativeName([x509.RFC822Name(email)]),
                critical=False,
            )
            .add_extension(
                x509.ExtendedKeyUsage([
                    ExtendedKeyUsageOID.CLIENT_AUTH,
                    ExtendedKeyUsageOID.EMAIL_PROTECTION,
                ]),
                critical=False,
            )
            .sign(self._root_key, hashes.SHA256())
        )

        cert_pem = cert.public_bytes(serialization.Encoding.PEM).decode()
        serial = format(cert.serial_number, "x")

        logger.info("Issued certificate for user %s, serial: %s", user_id, serial)
        return {
            "certificate_pem": cert_pem,
            "serial_number": serial,
            "not_valid_before": now.isoformat(),
            "not_valid_after": not_after.isoformat(),
            "issuer": self._root_ca.subject.rfc4514_string(),
        }

    def get_root_ca_pem(self) -> str:
        """Return the Root CA certificate in PEM format."""
        if self._root_ca is None:
            raise RuntimeError("PKI not initialised.")
        return self._root_ca.public_bytes(serialization.Encoding.PEM).decode()

    def verify_certificate(self, cert_pem: str) -> dict[str, Any]:
        """Verify a certificate against the Root CA."""
        try:
            cert = x509.load_pem_x509_certificate(cert_pem.encode())
            # Basic validation: check issuer matches our root CA
            is_valid = cert.issuer == self._root_ca.subject
            return {
                "valid": is_valid,
                "serial": format(cert.serial_number, "x"),
                "subject": cert.subject.rfc4514_string(),
                "not_valid_before": cert.not_valid_before.isoformat(),
                "not_valid_after": cert.not_valid_after.isoformat(),
            }
        except Exception as e:
            return {"valid": False, "error": str(e)}


# Singleton instance
pki_service = PKIService()
