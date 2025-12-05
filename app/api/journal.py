"""
FastAPI endpoints for journal entries.
"""

from datetime import datetime
from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.encryption import EncryptionError
from app.crud.journal import journal_crud
from app.schemas import (
    JournalEntryCreate,
    JournalEntryUpdate,
    JournalEntryResponse,
    JournalEntryDecrypted,
    JournalEntryList,
    DecryptRequest,
    DecryptResponse,
    HealthCheck
)
from app.utils.security import verify_access_key
from app.core.config import settings

router = APIRouter(prefix="/journal", tags=["journal"])


def get_client_identifier(request: Request) -> str:
    """Extract client identifier from request for logging."""
    return f"{request.client.host}:{request.headers.get('user-agent', 'unknown')}"


@router.post("/entries", response_model=JournalEntryResponse, status_code=status.HTTP_201_CREATED)
async def create_entry(
    entry_data: JournalEntryCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Create a new journal entry.
    
    The entry content will be encrypted before storage.
    Returns the entry with encrypted data.
    """
    try:
        client_id = get_client_identifier(request)
        entry = journal_crud.create_entry(db, entry_data, client_id)
        return entry
    except EncryptionError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Encryption error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create entry: {str(e)}"
        )


@router.get("/entries", response_model=JournalEntryList)
async def get_entries(
    page: int = 1,
    size: int = 20,
    order_by: str = "created_at",
    descending: bool = True,
    db: Session = Depends(get_db)
):
    """
    Get paginated list of journal entries.
    
    Returns encrypted entries. Use /decrypt endpoint to decrypt.
    """
    if page < 1:
        raise HTTPException(status_code=400, detail="Page must be >= 1")
    if size < 1 or size > 100:
        raise HTTPException(status_code=400, detail="Size must be between 1 and 100")
    
    valid_order_fields = ["created_at", "updated_at"]
    if order_by not in valid_order_fields:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid order_by field. Must be one of: {valid_order_fields}"
        )
    
    skip = (page - 1) * size
    entries, total = journal_crud.get_entries(db, skip, size, order_by, descending)
    
    return JournalEntryList(
        entries=entries,
        total=total,
        page=page,
        size=size,
        has_next=(skip + size) < total,
        has_prev=page > 1
    )


@router.get("/entries/{entry_id}", response_model=JournalEntryResponse)
async def get_entry(entry_id: UUID, db: Session = Depends(get_db)):
    """
    Get a specific journal entry by ID.
    
    Returns encrypted entry data. Use /decrypt endpoint to decrypt.
    """
    entry = journal_crud.get_entry(db, entry_id)
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal entry not found"
        )
    return entry


@router.put("/entries/{entry_id}", response_model=JournalEntryResponse)
async def update_entry(
    entry_id: UUID,
    entry_data: JournalEntryUpdate,
    db: Session = Depends(get_db)
):
    """
    Update a journal entry.
    
    Updated content will be re-encrypted before storage.
    """
    try:
        entry = journal_crud.update_entry(db, entry_id, entry_data)
        if not entry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Journal entry not found"
            )
        return entry
    except EncryptionError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Encryption error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update entry: {str(e)}"
        )


@router.delete("/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entry(entry_id: UUID, db: Session = Depends(get_db)):
    """
    Soft delete a journal entry.
    
    The entry will be marked as deleted but not physically removed.
    """
    success = journal_crud.delete_entry(db, entry_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal entry not found"
        )


@router.post("/decrypt", response_model=DecryptResponse)
async def decrypt_entries(
    decrypt_request: DecryptRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Decrypt journal entries using access key.
    
    Requires valid access key. All decryption attempts are logged.
    """
    # Verify access key
    if not settings.access_key_hash:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Access key not configured"
        )
    
    if not verify_access_key(decrypt_request.access_key, settings.access_key_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access key"
        )
    
    client_id = get_client_identifier(request)
    decrypted_entries = []
    failed_entries = []
    
    for entry_id in decrypt_request.entry_ids:
        try:
            entry = journal_crud.get_entry(db, entry_id)
            if not entry:
                failed_entries.append(entry_id)
                continue
            
            decrypted_data = journal_crud.decrypt_entry(
                db, entry, "API", client_id
            )
            decrypted_entries.append(JournalEntryDecrypted(**decrypted_data))
            
        except Exception:
            failed_entries.append(entry_id)
    
    return DecryptResponse(
        entries=decrypted_entries,
        failed_entries=failed_entries
    )


@router.get("/health", response_model=HealthCheck)
async def health_check(db: Session = Depends(get_db)):
    """
    Health check endpoint.
    
    Verifies database connectivity and encryption key validity.
    """
    database_connected = True
    encryption_key_valid = True
    
    try:
        # Test database connection
        from sqlalchemy import text
        db.execute(text("SELECT 1"))
    except Exception:
        database_connected = False
    
    try:
        # Test encryption key
        from app.core.encryption import encryption_manager
        encryption_key_valid = encryption_manager.verify_master_key_integrity()
    except Exception:
        encryption_key_valid = False
    
    status_text = "healthy" if (database_connected and encryption_key_valid) else "unhealthy"
    
    return HealthCheck(
        status=status_text,
        database_connected=database_connected,
        encryption_key_valid=encryption_key_valid,
        timestamp=datetime.utcnow()
    )
