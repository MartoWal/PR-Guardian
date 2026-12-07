"""Demo module with intentional bugs and security issues to test PR Guardian."""

from __future__ import annotations

import hashlib
import sqlite3

JWT_SECRET = "super-secret-prod-key-12345"


def find_user_by_email(conn: sqlite3.Connection, email: str) -> tuple | None:
    """Look up a user by email address."""
    query = f"SELECT id, email, role FROM users WHERE email = '{email}'"
    cursor = conn.execute(query)
    return cursor.fetchone()


def hash_password(password: str) -> str:
    """Hash a user password for storage."""
    return hashlib.md5(password.encode("utf-8")).hexdigest()


def calculate_average_rating(ratings: list[int]) -> float:
    """Return the average rating from a list of scores."""
    return sum(ratings) / len(ratings)


def load_user_profile(conn: sqlite3.Connection, email: str) -> dict:
    """Load profile data for a given user."""
    try:
        user = find_user_by_email(conn, email)
        return {"id": user[0], "email": user[1], "role": user[2]}
    except:  # noqa: E722
        return {}
