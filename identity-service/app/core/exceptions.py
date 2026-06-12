"""
Custom exception classes for identity-service.
These mirror the shared library exceptions but are self-contained
so the service can be deployed without the shared package.
"""


class AppException(Exception):
    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"
    message: str = "An internal error occurred"

    def __init__(self, message: str | None = None, details: dict | None = None):
        self.message = message or self.__class__.message
        self.details = details or {}
        super().__init__(self.message)


class InvalidCredentialsError(AppException):
    status_code = 401
    error_code = "INVALID_CREDENTIALS"
    message = "Invalid email or password"


class TokenInvalidError(AppException):
    status_code = 401
    error_code = "TOKEN_INVALID"
    message = "Authentication token is invalid or expired"


class TokenExpiredError(AppException):
    status_code = 401
    error_code = "TOKEN_EXPIRED"
    message = "Authentication token has expired"


class MFARequiredError(AppException):
    status_code = 403
    error_code = "MFA_REQUIRED"
    message = "Multi-factor authentication required"


class MFAInvalidError(AppException):
    status_code = 403
    error_code = "MFA_INVALID"
    message = "Invalid MFA code"


class AccountDisabledError(AppException):
    status_code = 403
    error_code = "ACCOUNT_DISABLED"
    message = "Your account has been disabled"


class AccountLockedError(AppException):
    status_code = 403
    error_code = "ACCOUNT_LOCKED"
    message = "Account temporarily locked due to too many failed login attempts"


class NotFoundError(AppException):
    status_code = 404
    error_code = "NOT_FOUND"
    message = "Resource not found"


class ConflictError(AppException):
    status_code = 409
    error_code = "CONFLICT"
    message = "A conflict occurred"


class PermissionDeniedError(AppException):
    status_code = 403
    error_code = "PERMISSION_DENIED"
    message = "Insufficient permissions"


class FaydaIntegrationError(AppException):
    status_code = 502
    error_code = "FAYDA_ERROR"
    message = "Fayda/eID service error"


class PKIError(AppException):
    status_code = 500
    error_code = "PKI_ERROR"
    message = "PKI operation failed"


class SignatureError(AppException):
    status_code = 500
    error_code = "SIGNATURE_ERROR"
    message = "Digital signature operation failed"
