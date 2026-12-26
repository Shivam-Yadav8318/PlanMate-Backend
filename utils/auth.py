
import os
import jwt

from datetime import datetime, timedelta, timezone
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from dotenv import load_dotenv


# -----------------------------------
# ENVIRONMENT CONFIGURATION
# -----------------------------------

load_dotenv()

password_hash = PasswordHash.recommended()

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")

EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
)

if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY is missing from environment variables"
    )


# -----------------------------------
# PASSWORD HASHING
# -----------------------------------

def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(
    password: str,
    hashed_password: str
) -> bool:
    return password_hash.verify(
        password,
        hashed_password
    )


# -----------------------------------
# CREATE JWT ACCESS TOKEN
# -----------------------------------

def create_access_token(user_id: str) -> str:

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "exp": expire
    }

    token = jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return token


# -----------------------------------
# DECODE JWT ACCESS TOKEN
# -----------------------------------

def decode_access_token(token: str) -> dict:

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        if not isinstance(payload, dict):
            raise InvalidTokenError(
                "Invalid token payload"
            )

        return payload

    except InvalidTokenError:
        raise

    except Exception as error:
        raise InvalidTokenError(
            "Unable to decode authentication token"
        ) from error
