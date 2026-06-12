"""
Identity Service — Digital Signature Service
RSA-PSS and ECDSA signing, PAdES PDF signature, signature verification.
"""
from __future__ import annotations

import base64
import hashlib
import logging
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa, utils

logger = logging.getLogger(__name__)


class SignatureService:
    """
    Digital signature operations for the E-Services Platform.

    Supports:
    - RSA-PSS detached signatures
    - ECDSA detached signatures
    - PDF digital signatures (PAdES B-B)
    - Signature verification
    """

    # ── RSA-PSS Signing ───────────────────────────────────────────────────────

    @staticmethod
    def sign_data_rsa(data: bytes, private_key_pem: str) -> str:
        """
        Sign data using RSA-PSS with SHA-256.

        Returns:
            Base64-encoded signature string
        """
        from app.core.exceptions import SignatureError

        try:
            private_key = serialization.load_pem_private_key(
                private_key_pem.encode(), password=None
            )
            signature = private_key.sign(
                data,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH,
                ),
                hashes.SHA256(),
            )
            return base64.b64encode(signature).decode()
        except Exception as e:
            logger.error("RSA-PSS signing failed: %s", e)
            raise SignatureError(str(e))

    @staticmethod
    def verify_signature_rsa(
        data: bytes,
        signature_b64: str,
        public_key_pem: str,
    ) -> bool:
        """Verify an RSA-PSS signature."""
        try:
            public_key = serialization.load_pem_public_key(public_key_pem.encode())
            sig_bytes = base64.b64decode(signature_b64)
            public_key.verify(
                sig_bytes,
                data,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH,
                ),
                hashes.SHA256(),
            )
            return True
        except InvalidSignature:
            return False
        except Exception as e:
            logger.error("RSA verification error: %s", e)
            return False

    # ── ECDSA Signing ─────────────────────────────────────────────────────────

    @staticmethod
    def sign_data_ecdsa(data: bytes, private_key_pem: str) -> str:
        """Sign data using ECDSA with SHA-256."""
        from app.core.exceptions import SignatureError

        try:
            private_key = serialization.load_pem_private_key(
                private_key_pem.encode(), password=None
            )
            signature = private_key.sign(data, ec.ECDSA(hashes.SHA256()))
            return base64.b64encode(signature).decode()
        except Exception as e:
            raise SignatureError(str(e))

    @staticmethod
    def verify_signature_ecdsa(
        data: bytes,
        signature_b64: str,
        public_key_pem: str,
    ) -> bool:
        """Verify an ECDSA signature."""
        try:
            public_key = serialization.load_pem_public_key(public_key_pem.encode())
            sig_bytes = base64.b64decode(signature_b64)
            public_key.verify(sig_bytes, data, ec.ECDSA(hashes.SHA256()))
            return True
        except InvalidSignature:
            return False

    # ── Document Hash ─────────────────────────────────────────────────────────

    @staticmethod
    def compute_document_hash(data: bytes, algorithm: str = "sha256") -> str:
        """Compute SHA-256 or SHA-512 hash of data, returning hex digest."""
        if algorithm == "sha512":
            return hashlib.sha512(data).hexdigest()
        return hashlib.sha256(data).hexdigest()

    # ── PDF Signing (PAdES) ───────────────────────────────────────────────────

    @staticmethod
    def sign_pdf(
        pdf_bytes: bytes,
        certificate_pem: str,
        private_key_pem: str,
        reason: str = "Signed by E-Services Platform",
        location: str = "Addis Ababa, Ethiopia",
    ) -> bytes:
        """
        Apply a PAdES B-B (baseline B) digital signature to a PDF.
        Requires the 'pyhanko' library.
        """
        from app.core.exceptions import SignatureError

        try:
            from pyhanko.sign import signers
            from pyhanko.sign.fields import SigFieldSpec
            from pyhanko_certvalidator import CertificateValidator

            from pyhanko.pdf_utils.reader import PdfFileReader
            from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
            import io

            signer = signers.SimpleSigner.load(
                private_key_pem.encode() if isinstance(private_key_pem, str) else private_key_pem,
                cert_pem=certificate_pem.encode() if isinstance(certificate_pem, str) else certificate_pem,
            )

            reader = PdfFileReader(io.BytesIO(pdf_bytes))
            writer = IncrementalPdfFileWriter(io.BytesIO(pdf_bytes))

            output = io.BytesIO()
            signers.sign_pdf(
                writer,
                signers.PdfSignatureMetadata(
                    field_name="Signature",
                    reason=reason,
                    location=location,
                ),
                signer=signer,
                output=output,
            )
            return output.getvalue()
        except ImportError:
            raise SignatureError("pyhanko is required for PDF signing. Install it with: pip install pyhanko")
        except Exception as e:
            logger.error("PDF signing failed: %s", e)
            raise SignatureError(f"PDF signing failed: {e}")

    # ── Convenience ───────────────────────────────────────────────────────────

    def sign_document(
        self,
        data: bytes,
        private_key_pem: str,
        algorithm: str = "rsa-pss",
    ) -> dict[str, Any]:
        """
        Sign binary data and return a signature envelope.

        Returns:
            {
                "hash": str,        # SHA-256 hex digest of original data
                "algorithm": str,
                "signature": str,   # base64-encoded signature
            }
        """
        doc_hash = self.compute_document_hash(data)

        if algorithm == "ecdsa":
            sig = self.sign_data_ecdsa(data, private_key_pem)
        else:
            sig = self.sign_data_rsa(data, private_key_pem)

        return {
            "hash": doc_hash,
            "algorithm": algorithm,
            "signature": sig,
        }

    def verify_document(
        self,
        data: bytes,
        signature: str,
        public_key_pem: str,
        algorithm: str = "rsa-pss",
    ) -> dict[str, Any]:
        """Verify a signed document."""
        doc_hash = self.compute_document_hash(data)

        if algorithm == "ecdsa":
            valid = self.verify_signature_ecdsa(data, signature, public_key_pem)
        else:
            valid = self.verify_signature_rsa(data, signature, public_key_pem)

        return {
            "valid": valid,
            "hash": doc_hash,
            "algorithm": algorithm,
        }


signature_service = SignatureService()
