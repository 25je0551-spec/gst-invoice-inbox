
import os

from dotenv import load_dotenv
from pwdlib import PasswordHash

# Load variables from the project's .env file.
load_dotenv()

# Use Argon2 as the recommended password hashing algorithm.
password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """
    Hash a plain-text password before storing it.
    """
    if not password or len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")

    if len(password) > 128:
        raise ValueError("Password cannot exceed 128 characters.")

    return password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """
    Compare a login password with its stored hash.
    """
    if not password or not hashed_password:
        return False

    return password_hasher.verify(password, hashed_password)


def get_session_secret() -> str:
    """
    Retrieve the secret used to sign session cookies.
    """
    secret = os.getenv("SESSION_SECRET")

    if not secret:
        raise RuntimeError(
            "SESSION_SECRET is missing. Add it to your .env file."
        )

    if len(secret) < 32:
        raise RuntimeError(
            "SESSION_SECRET must contain at least 32 characters."
        )

    return secret
