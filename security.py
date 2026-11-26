"""Small standard-library helpers for salted PBKDF2 password/PIN storage."""
import hashlib
import hmac
import secrets

ITERATIONS = 240_000


def hash_secret(secret: str) -> tuple[str, str]:
    """Return (salt_hex, hash_hex). Never store the original secret."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", secret.encode("utf-8"), salt, ITERATIONS
    )
    return salt.hex(), digest.hex()


def verify_secret(secret: str, salt_hex: str, expected_hash: str) -> bool:
    """Verify a candidate secret without ordinary string comparison."""
    salt = bytes.fromhex(salt_hex)
    digest = hashlib.pbkdf2_hmac(
        "sha256", secret.encode("utf-8"), salt, ITERATIONS
    ).hex()
    return hmac.compare_digest(digest, expected_hash)


def validate_pin(pin: str) -> None:
    if not pin.isdigit() or not 4 <= len(pin) <= 8:
        raise ValueError("PIN must contain 4 to 8 digits.")


def validate_admin_password(password: str) -> None:
    if len(password) < 10:
        raise ValueError("Admin password must be at least 10 characters long.")
