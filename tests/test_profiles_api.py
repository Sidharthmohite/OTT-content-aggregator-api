import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.core.database import Base, get_db
from src.core.security import create_access_token
from src.main import app
from src.models.user import User
from tests.auth_test_helpers import authenticated_test_client


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    try:
        with authenticated_test_client(app, testing_session) as test_client:
            yield test_client, testing_session
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_profile_crud_and_owner_scoping(client):
    test_client, testing_session = client
    created = test_client.post(
        "/profiles/",
        json={"name": "Kids", "is_kids_profile": True, "max_age": 13},
    )
    assert created.status_code == 201
    profile = created.json()
    assert profile["is_kids_profile"] is True
    assert profile["max_age"] == 13
    assert profile["is_default"] is False

    listing = test_client.get("/profiles/")
    assert listing.status_code == 200
    assert [item["name"] for item in listing.json()] == ["Kids"]

    update = test_client.patch(
        f"/profiles/{profile['id']}",
        json={"name": "Children", "max_age": 7},
    )
    assert update.status_code == 200
    assert update.json()["name"] == "Children"
    assert update.json()["max_age"] == 7

    with testing_session() as db:
        other_user = User(
            email="other-profile-owner@example.com",
            username="other_profile_owner",
            hashed_password="unused-in-this-test",
            is_active=True,
            is_superuser=False,
        )
        db.add(other_user)
        db.commit()
        token = create_access_token({"sub": str(other_user.id)})

    with TestClient(
        app,
        headers={"Authorization": f"Bearer {token}"},
    ) as other_client:
        response = other_client.get(f"/profiles/{profile['id']}")
    assert response.status_code == 404


def test_kids_profile_age_limit_is_validated(client):
    test_client, _ = client
    too_old = test_client.post(
        "/profiles/",
        json={"name": "Kids", "is_kids_profile": True, "max_age": 16},
    )
    assert too_old.status_code == 422

    adult = test_client.post("/profiles/", json={"name": "Adult"})
    assert adult.status_code == 201
    invalid_update = test_client.patch(
        f"/profiles/{adult.json()['id']}",
        json={"is_kids_profile": True},
    )
    assert invalid_update.status_code == 422


def test_profile_title_list_filters_by_age(client):
    test_client, _ = client
    profile = test_client.post(
        "/profiles/",
        json={"name": "Kids", "is_kids_profile": True, "max_age": 13},
    )
    assert profile.status_code == 201

    child_title = test_client.post(
        "/titles/",
        json={
            "title": "Family Film",
            "content_type": "movie",
            "release_year": 2020,
            "language": "English",
            "minimum_age": 7,
        },
    )
    adult_title = test_client.post(
        "/titles/",
        json={
            "title": "Mature Film",
            "content_type": "movie",
            "release_year": 2021,
            "language": "English",
            "minimum_age": 18,
        },
    )
    assert child_title.status_code == 201
    assert adult_title.status_code == 201

    response = test_client.get(f"/profiles/{profile.json()['id']}/titles")
    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == ["Family Film"]


def test_profile_limit_and_default_profile_registration(client):
    test_client, testing_session = client
    for index in range(5):
        response = test_client.post("/profiles/", json={"name": f"Profile {index}"})
        assert response.status_code == 201

    over_limit = test_client.post("/profiles/", json={"name": "One Too Many"})
    assert over_limit.status_code == 409

    registered = test_client.post(
        "/auth/register",
        json={
            "email": "new-profile-user@example.com",
            "username": "new_profile_user",
            "password": "ValidPass123!",
        },
    )
    assert registered.status_code == 201
    with testing_session() as db:
        user = db.query(User).filter_by(username="new_profile_user").one()
        defaults = [profile for profile in user.profiles if profile.is_default]
        assert len(defaults) == 1
        assert defaults[0].name == "new_profile_user"


def test_default_profile_cannot_be_deleted(client):
    test_client, testing_session = client
    with testing_session() as db:
        user = db.query(User).filter_by(username="crud_test").one()
        from src.models.profile import Profile

        profile = Profile(
            user_id=user.id,
            name="Main",
            is_default=True,
            is_kids_profile=False,
            max_age=18,
        )
        db.add(profile)
        db.commit()
        profile_id = profile.id

    response = test_client.delete(f"/profiles/{profile_id}")
    assert response.status_code == 409
