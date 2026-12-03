from collections.abc import Generator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from mahe_metering.api.dependencies import get_db
from mahe_metering.api.main import app
from mahe_metering.api.rate_limit import login_rate_limiter
from mahe_metering.api.security import hash_password
from mahe_metering.db.models import MeterType, Role, User, UserRole
from mahe_metering.db.session import engine


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    with engine.connect() as connection:
        outer_transaction = connection.begin()
        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
            autoflush=False,
            expire_on_commit=False,
        )
        try:
            yield session
        finally:
            session.close()
            outer_transaction.rollback()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    login_rate_limiter.clear()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        login_rate_limiter.clear()


@pytest.fixture
def actors(db_session: Session) -> dict[str, User]:
    roles = {
        role.name: role
        for role in db_session.scalars(
            select(Role).where(Role.name.in_(["ADMIN", "OPERATOR", "READER"]))
        ).all()
    }
    assert set(roles) == {"ADMIN", "OPERATOR", "READER"}, "Run alembic upgrade head before API tests"
    token = uuid4().hex
    users = {}
    for role_name in roles:
        username = f"test_{role_name.lower()}_{token}"
        user = User(
            name=f"Test {role_name}",
            username=username,
            email=f"{username}@example.invalid",
            password_hash=hash_password("correct horse battery staple"),
            user_roles=[UserRole(role=roles[role_name])],
        )
        db_session.add(user)
        users[role_name] = user
    db_session.flush()
    return users


@pytest.fixture
def electricity_type_id(db_session: Session) -> int:
    meter_type = db_session.scalar(select(MeterType).where(MeterType.name == "ELECTRICITY"))
    assert meter_type is not None, "Run alembic upgrade head before API tests"
    return meter_type.id
