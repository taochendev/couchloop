"""
Database models for journal entries.
"""

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import Column, String, Text, DateTime, Boolean, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.core.database import Base


class JournalEntry(Base):
    """
    Journal entry model with UUID-only identity and encrypted content.
    
    Security Features:
    - UUID-only identification (no sequential IDs)
    - Encrypted content stored as base64 strings
    - Separate nonce storage for encryption
    - Timestamps for audit trails
    - No personally identifiable information in plaintext
    """
    
    __tablename__ = "journal_entries"
    
    # Primary key: UUID only, no sequential IDs for privacy
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False,
        index=True
    )
    
    # Encrypted content (base64 encoded)
    encrypted_content = Column(Text, nullable=False)
    
    # Encryption nonce (base64 encoded) - stored separately from content
    encryption_nonce = Column(String(255), nullable=False)
    
    # Optional encrypted title for quick reference
    encrypted_title = Column(Text, nullable=True)
    title_nonce = Column(String(255), nullable=True)
    
    # Timestamps for audit and organization
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True
    )
    
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        index=True
    )
    
    # Soft delete flag instead of actual deletion for audit purposes
    is_deleted = Column(Boolean, default=False, nullable=False, index=True)
    
    # Optional tags (encrypted) for categorization
    encrypted_tags = Column(Text, nullable=True)
    tags_nonce = Column(String(255), nullable=True)
    
    # Content hash for integrity verification (hash of encrypted content)
    content_hash = Column(String(255), nullable=False)
    
    # Size of original content (for analytics without decryption)
    content_size = Column(String(50), nullable=True)  # Stored as encrypted string
    size_nonce = Column(String(255), nullable=True)
    
    # Database indexes for efficient querying without revealing patterns
    __table_args__ = (
        # Index on creation time for chronological queries
        Index('idx_created_at_not_deleted', 'created_at', postgresql_where=(is_deleted == False)),
        # Index on updated time for recent changes
        Index('idx_updated_at_not_deleted', 'updated_at', postgresql_where=(is_deleted == False)),
        # Partial index excluding soft-deleted entries
        Index('idx_active_entries', 'id', postgresql_where=(is_deleted == False)),
    )
    
    def __repr__(self) -> str:
        return f"<JournalEntry(id={self.id}, created_at={self.created_at})>"
    
    @property
    def uuid_str(self) -> str:
        """Get UUID as string."""
        return str(self.id)


class DecryptLog(Base):
    """
    Audit log for decryption events.
    
    Security Features:
    - Logs all decryption attempts
    - Records access patterns
    - Immutable audit trail
    """
    
    __tablename__ = "decrypt_logs"
    
    # Primary key: UUID for this log entry
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False
    )
    
    # UUID of the journal entry that was decrypted
    entry_id = Column(
        UUID(as_uuid=True),
        nullable=False,
        index=True
    )
    
    # Timestamp of decryption event
    decrypted_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True
    )
    
    # Source of decryption request (API, CLI, etc.)
    access_method = Column(String(50), nullable=False)
    
    # Success or failure of decryption
    success = Column(Boolean, nullable=False, index=True)
    
    # IP address or identifier (hashed for privacy)
    client_identifier_hash = Column(String(255), nullable=True)
    
    # Additional context (encrypted)
    encrypted_context = Column(Text, nullable=True)
    context_nonce = Column(String(255), nullable=True)
    
    def __repr__(self) -> str:
        return f"<DecryptLog(entry_id={self.entry_id}, success={self.success}, decrypted_at={self.decrypted_at})>"
