# Security Guidelines

## Overview

This document outlines security best practices for the E-Services Platform.

## Critical Security Issues Fixed

### 1. Hardcoded Database Credentials ✅
- **Issue**: Credentials were hardcoded in `shared/database.py`
- **Fix**: All credentials now loaded from environment variables
- **Action**: Set `DATABASE_URL` and service-specific DB URLs in `.env`

### 2. CORS Misconfiguration ✅
- **Issue**: `allow_origins=*` with `allow_credentials=true` allows CSRF attacks
- **Fix**: 
  - CORS origins now explicitly defined in `.env.example` as JSON array
  - Only specific HTTP methods allowed: GET, POST, PUT, DELETE, PATCH
  - Specific headers allowed, not `*`
- **Action**: Review `CORS_ORIGINS` in `.env` before deployment

### 3. Weak JWT Configuration ✅
- **Issue**: Long refresh token TTL (7 days) with no revocation mechanism
- **Fix**:
  - Added token revocation via Redis blacklist
  - Tokens can be invalidated on logout
  - See `identity-service/app/core/jwt.py`
- **Action**: Implement logout endpoint that calls `revoke_token()`

### 4. Missing Input Validation ✅
- **Issue**: No Pydantic schemas, risk of injection attacks
- **Fix**: Added comprehensive schemas in `identity-service/app/schemas/user.py`
  - Username validation (alphanumeric + underscores/hyphens)
  - Password strength enforcement (12+ chars, uppercase, digit, special)
  - Email validation
- **Action**: Apply to all request payloads

### 5. No Per-User Rate Limiting ✅
- **Issue**: Only global rate limiting, no per-user protection
- **Fix**: Implemented per-user rate limiting in `api-gateway/app/middleware/rate_limiter.py`
  - Sliding window algorithm using Redis
  - Falls back gracefully if Redis unavailable
- **Action**: Configure `RATE_LIMIT_REQUESTS_PER_MINUTE` per environment

### 6. Weak Default Credentials ✅
- **Issue**: Placeholder passwords like "minioadmin" in compose file
- **Fix**: `.env.example` now includes generation commands
- **Action**: Generate strong credentials before deployment
  ```bash
  openssl rand -base64 32
  ```

## Ongoing Security Practices

### Authentication & Authorization
- ✅ RS256 JWT with RSA-2048 keys
- ✅ MFA support via TOTP
- ✅ Token revocation on logout
- ✅ Role-based access control (RBAC)
- ⚠️ TODO: Implement refresh token rotation

### Data Protection
- ✅ Async database connections (no blocking)
- ✅ Parameterized queries (prevents SQL injection)
- ✅ Password hashing with Argon2
- ✅ PKI/X.509 certificate support
- ⚠️ TODO: Database encryption at rest

### API Security
- ✅ Rate limiting (per-user + global)
- ✅ CORS restricted to specific origins
- ✅ Security headers (HSTS, X-Frame-Options, CSP, etc.)
- ✅ Request logging for audit trail
- ✅ JWT validation on all protected routes
- ⚠️ TODO: API versioning & deprecation policy

### Infrastructure
- ✅ Health checks on all services
- ✅ Secrets management via Docker secrets
- ✅ Multi-database per service (data isolation)
- ✅ Redis connection pooling
- ⚠️ TODO: TLS for inter-service communication
- ⚠️ TODO: Network policies in Kubernetes

## Environment Variables Security

### Never Commit `.env`
```bash
# .env is in .gitignore
echo ".env" >> .gitignore
```

### Generate Secrets Safely
```bash
# Generate a 64-character random string
SECRET_KEY=$(openssl rand -base64 48)

# Generate RSA key pair for JWT
make keys

# Generate strong passwords
DB_PASSWORD=$(openssl rand -base64 32)
RABBITMQ_PASSWORD=$(openssl rand -base64 32)
```

### Production Secrets Management
- Use AWS Secrets Manager / HashiCorp Vault
- Mount via Docker secrets (not environment variables)
- Rotate credentials regularly
- Never store in version control

## Password Policy

The identity service enforces strong passwords:
- **Minimum length**: 12 characters (configurable via `PASSWORD_MIN_LENGTH`)
- **Require uppercase**: At least one A-Z
- **Require digits**: At least one 0-9
- **Require special characters**: At least one `!@#$%^&*()...`

Example valid password: `Secure@Pass123`

## Audit Logging

All requests are logged with:
- Timestamp
- User ID
- HTTP method & path
- Response status
- Latency

Logs are structured JSON for easy parsing:
```json
{
  "timestamp": "2024-01-15T10:30:45.123456Z",
  "request_id": "abc-123-def",
  "user_id": "user-42",
  "method": "POST",
  "path": "/api/v1/auth/login",
  "status": 200,
  "latency_ms": 145.67,
  "client_ip": "192.168.1.100"
}
```

## Testing Security

### Run security checks
```bash
# Audit dependencies for known vulnerabilities
pip-audit --desc

# Check for hardcoded secrets
detect-secrets scan --baseline .secrets.baseline

# Lint code for security issues
bandit -r identity-service/app
```

### Test authentication
```bash
# Generate JWT and verify
curl -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Secure@Pass123"}'

# Verify token
curl -H "Authorization: Bearer <token>" \
  http://localhost:8000/gateway/auth/verify
```

### Test rate limiting
```bash
# Should succeed
for i in {1..120}; do curl http://localhost:8000/health; done

# Should fail with 429
curl http://localhost:8000/health
```

## Deployment Checklist

- [ ] All `CHANGE_ME` values replaced in `.env`
- [ ] `SECRET_KEY` is a strong random string
- [ ] `CORS_ORIGINS` restricted to known domains
- [ ] Database credentials use strong passwords (20+ chars)
- [ ] JWT keys generated and mounted as Docker secrets
- [ ] HTTPS enabled in production (Traefik ACME)
- [ ] Network policies restrict inter-service traffic
- [ ] Audit logs configured and monitored
- [ ] Regular security audits scheduled
- [ ] Incident response plan documented

## Resources

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [JWT Best Practices](https://tools.ietf.org/html/rfc8725)
- [NIST Password Guidelines](https://pages.nist.gov/800-63-3/sp800-63b.html)

## Reporting Security Issues

Please report security vulnerabilities responsibly to: `security@eservices.gov.et`

Do not open public issues for security vulnerabilities.
