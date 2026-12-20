"""Thin delegation layer exposing Member 2's shared MongoDB provider to Member 3."""

from pymongo.database import Database

from app.core.database import get_db


def get_database() -> Database:
    return get_db()
