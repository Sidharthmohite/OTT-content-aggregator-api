from contextlib import contextmanager
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.core.security import create_access_token
from src.models.user import User


@contextmanager
def authenticated_test_client(app, session_factory):
    with session_factory() as db:
        user = User(
            email="crud-test@example.com",
            username="crud_test",
            hashed_password="unused-in-these-tests",
            is_active=True,
            is_superuser=True,
        )
        db.add(user)
        db.commit()
        token = create_access_token({"sub": str(user.id)})

    with patch("src.core.database.SessionLocal", session_factory):
        with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
            yield client
