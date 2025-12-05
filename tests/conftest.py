"""
Pytest configuration and fixtures.
"""

import pytest
import tempfile
import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.core.database import Base, get_db
from app.main import app
from app.core.config import settings
from app.utils.security import generate_access_key, hash_access_key


@pytest.fixture(scope="session")
def temp_dir():
    """Create a temporary directory for test files."""
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir)


@pytest.fixture(scope="session")
def test_database_url(temp_dir):
    """Create a test database URL."""
    return f"sqlite:///{temp_dir}/test.db"


@pytest.fixture(scope="session")
def test_engine(test_database_url):
    """Create a test database engine."""
    engine = create_engine(
        test_database_url,
        connect_args={"check_same_thread": False}
    )
    return engine


@pytest.fixture(scope="session")
def test_session_factory(test_engine):
    """Create a test session factory."""
    return sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture
def test_db(test_engine, test_session_factory):
    """Create test database tables and session."""
    # Create tables
    Base.metadata.create_all(bind=test_engine)
    
    # Create session
    db = test_session_factory()
    
    try:
        yield db
    finally:
        db.close()
        # Clean up tables
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def test_client(test_db, temp_dir):
    """Create a test client with test database."""
    # Override settings for testing
    original_database_url = settings.database_url
    original_master_key_path = settings.master_key_path
    original_decrypt_log_file = settings.decrypt_log_file
    
    settings.database_url = f"sqlite:///{temp_dir}/test.db"
    settings.master_key_path = str(temp_dir / "test_master.key")
    settings.decrypt_log_file = str(temp_dir / "test_decrypt.log")
    
    # Override database dependency
    def override_get_db():
        try:
            yield test_db
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    
    client = TestClient(app)
    
    yield client
    
    # Restore original settings
    settings.database_url = original_database_url
    settings.master_key_path = original_master_key_path
    settings.decrypt_log_file = original_decrypt_log_file
    
    # Clear dependency overrides
    app.dependency_overrides.clear()


@pytest.fixture
def test_access_key():
    """Generate a test access key and its hash."""
    access_key = generate_access_key()
    hashed_key = hash_access_key(access_key)
    return access_key, hashed_key


@pytest.fixture
def authenticated_client(test_client, test_access_key):
    """Create a test client with configured access key."""
    access_key, hashed_key = test_access_key
    
    # Override access key hash setting
    original_access_key_hash = settings.access_key_hash
    settings.access_key_hash = hashed_key
    
    yield test_client, access_key
    
    # Restore original setting
    settings.access_key_hash = original_access_key_hash


@pytest.fixture
def sample_entry_data():
    """Sample journal entry data for testing."""
    return {
        "title": "Test Entry",
        "content": "This is a test journal entry with some content to encrypt.",
        "tags": ["test", "sample", "encryption"]
    }
