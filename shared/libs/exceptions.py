"""
Shared exception hierarchy for all E-Services Platform microservices.
Use these instead of raising raw HTTPException for consistent error responses.
"""
from http import HTTPStatus


class AppException(Exception):
    """Base exception for all application-level errors."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"
    message: str = "An internal error occurred"

    def __init__(self, message: str | None = None, details: dict | None = None):
        self.message = message or self.__class__.message
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> dict:
        return {
            "code": self.error_code,
            "message": self.message,
            "details": self.details,
        }


# ---- 400 Bad Request ----------------------------------------

class ValidationError(AppException):
    status_code = 400
    error_code = "VALIDATION_ERROR"
    message = "Request validation failed"


class BadRequestError(AppException):
    status_code = 400
    error_code = "BAD_REQUEST"
    message = "Bad request"


# ---- 401 Unauthorized ---------------------------------------

class AuthException(AppException):
    status_code = 401
    error_code = "UNAUTHORIZED"
    message = "Authentication required"


class InvalidCredentialsError(AuthException):
    error_code = "INVALID_CREDENTIALS"
    message = "Invalid username or password"


class TokenExpiredError(AuthException):
    error_code = "TOKEN_EXPIRED"
    message = "Authentication token has expired"


class TokenInvalidError(AuthException):
    error_code = "TOKEN_INVALID"
    message = "Authentication token is invalid"


class MFARequiredError(AuthException):
    status_code = 403
    error_code = "MFA_REQUIRED"
    message = "Multi-factor authentication is required"


class MFAInvalidError(AuthException):
    status_code = 403
    error_code = "MFA_INVALID"
    message = "Invalid MFA code"


# ---- 403 Forbidden ------------------------------------------

class PermissionDeniedError(AppException):
    status_code = 403
    error_code = "PERMISSION_DENIED"
    message = "You do not have permission to perform this action"


class AccountDisabledError(AppException):
    status_code = 403
    error_code = "ACCOUNT_DISABLED"
    message = "Your account has been disabled"


class AccountLockedError(AppException):
    status_code = 403
    error_code = "ACCOUNT_LOCKED"
    message = "Your account has been temporarily locked due to too many failed attempts"


# ---- 404 Not Found ------------------------------------------

class NotFoundError(AppException):
    status_code = 404
    error_code = "NOT_FOUND"
    message = "The requested resource was not found"


# ---- 409 Conflict -------------------------------------------

class ConflictError(AppException):
    status_code = 409
    error_code = "CONFLICT"
    message = "A conflict occurred with the current state of the resource"


class DuplicateError(ConflictError):
    error_code = "DUPLICATE_RESOURCE"
    message = "A resource with this identifier already exists"


# ---- 422 Unprocessable Entity -------------------------------

class UnprocessableError(AppException):
    status_code = 422
    error_code = "UNPROCESSABLE"
    message = "The request could not be processed"


# ---- 429 Too Many Requests ----------------------------------

class RateLimitError(AppException):
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"
    message = "Too many requests. Please slow down."


# ---- 503 Service Unavailable --------------------------------

class ServiceUnavailableError(AppException):
    status_code = 503
    error_code = "SERVICE_UNAVAILABLE"
    message = "The service is temporarily unavailable"


# ---- External Integration Errors ----------------------------

class FaydaIntegrationError(AppException):
    status_code = 502
    error_code = "FAYDA_INTEGRATION_ERROR"
    message = "Failed to communicate with Fayda/eID service"


class PKIError(AppException):
    status_code = 500
    error_code = "PKI_ERROR"
    message = "PKI operation failed"


class SignatureError(AppException):
    status_code = 500
    error_code = "SIGNATURE_ERROR"
    message = "Digital signature operation failed"
