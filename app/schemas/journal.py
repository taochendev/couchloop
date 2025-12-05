"""
Pydantic schemas for journal entries API.
"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field, validator


class JournalEntryBase(BaseModel):
    """Base schema for journal entries."""
    title: Optional[str] = Field(None, max_length=500, description="Entry title")
    content: str = Field(..., min_length=1, max_length=50000, description="Entry content")
    tags: Optional[List[str]] = Field(None, description="List of tags")


class JournalEntryCreate(JournalEntryBase):
    """Schema for creating journal entries."""
    
    @validator('tags')
    def validate_tags(cls, v):
        if v is not None:
            if len(v) > 20:
                raise ValueError('Maximum 20 tags allowed')
            for tag in v:
                if len(tag) > 50:
                    raise ValueError('Each tag must be 50 characters or less')
                if not tag.strip():
                    raise ValueError('Tags cannot be empty')
        return v


class JournalEntryUpdate(BaseModel):
    """Schema for updating journal entries."""
    title: Optional[str] = Field(None, max_length=500)
    content: Optional[str] = Field(None, min_length=1, max_length=50000)
    tags: Optional[List[str]] = Field(None)
    
    @validator('tags')
    def validate_tags(cls, v):
        if v is not None:
            if len(v) > 20:
                raise ValueError('Maximum 20 tags allowed')
            for tag in v:
                if len(tag) > 50:
                    raise ValueError('Each tag must be 50 characters or less')
                if not tag.strip():
                    raise ValueError('Tags cannot be empty')
        return v


class JournalEntryResponse(BaseModel):
    """Schema for journal entry responses (encrypted data)."""
    id: UUID
    encrypted_content: str
    encryption_nonce: str
    encrypted_title: Optional[str] = None
    title_nonce: Optional[str] = None
    encrypted_tags: Optional[str] = None
    tags_nonce: Optional[str] = None
    content_hash: str
    encrypted_content_size: Optional[str] = None
    size_nonce: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class JournalEntryDecrypted(BaseModel):
    """Schema for decrypted journal entry data."""
    id: UUID
    title: Optional[str] = None
    content: str
    tags: Optional[List[str]] = None
    content_size: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class JournalEntryList(BaseModel):
    """Schema for paginated journal entry list."""
    entries: List[JournalEntryResponse]
    total: int
    page: int
    size: int
    has_next: bool
    has_prev: bool


class DecryptRequest(BaseModel):
    """Schema for decryption requests."""
    access_key: str = Field(..., description="Access key for decryption")
    entry_ids: List[UUID] = Field(..., description="List of entry UUIDs to decrypt")
    
    @validator('entry_ids')
    def validate_entry_ids(cls, v):
        if len(v) == 0:
            raise ValueError('At least one entry ID required')
        if len(v) > 100:
            raise ValueError('Maximum 100 entries can be decrypted at once')
        return v


class DecryptResponse(BaseModel):
    """Schema for decryption responses."""
    entries: List[JournalEntryDecrypted]
    failed_entries: List[UUID]
    
    
class HealthCheck(BaseModel):
    """Schema for health check response."""
    status: str
    database_connected: bool
    encryption_key_valid: bool
    timestamp: datetime
