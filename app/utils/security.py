"""
Security utilities for access control and authentication.
"""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Optional
import bcrypt
from jose import JWTError, jwt

from app.core.config import settings


def verify_access_key(plain_key: str, hashed_key: str) -> bool:
    """
    Verify an access key against its hash.
    
    Args:
        plain_key: The plaintext access key
        hashed_key: The stored hash of the access key
    
    Returns:
        True if the key matches, False otherwise
    """
    try:
        return bcrypt.checkpw(plain_key.encode('utf-8'), hashed_key.encode('utf-8'))
    except Exception:
        return False


def hash_access_key(plain_key: str) -> str:
    """
    Hash an access key for storage.
    
    Args:
        plain_key: The plaintext access key
    
    Returns:
        Hashed access key
    """
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(plain_key.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def generate_access_key() -> str:
    """
    Generate a secure random access key.
    
    Returns:
        A secure random access key (limited to 72 bytes for bcrypt)
    """
    return secrets.token_urlsafe(48)  # ~64 characters, well under 72 byte limit


def hash_client_identifier(identifier: str) -> str:
    """
    Hash a client identifier for privacy-preserving logging.
    
    Args:
        identifier: Client identifier (IP address, user agent, etc.)
    
    Returns:
        SHA256 hash of the identifier
    """
    return hashlib.sha256(identifier.encode()).hexdigest()


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a JWT access token.
    
    Args:
        data: Data to encode in the token
        expires_delta: Optional expiration time delta
    
    Returns:
        JWT token string
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
    return encoded_jwt


def verify_token(token: str) -> Optional[dict]:
    """
    Verify and decode a JWT token.
    
    Args:
        token: JWT token string
    
    Returns:
        Decoded token data or None if invalid
    """
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        return payload
    except JWTError:
        return None


def secure_compare(a: str, b: str) -> bool:
    """
    Securely compare two strings to prevent timing attacks.
    
    Args:
        a: First string
        b: Second string
    
    Returns:
        True if strings are equal, False otherwise
    """
    return hmac.compare_digest(a.encode(), b.encode())
