"""
CRUD operations for journal entries.
"""

import hashlib
import json
import uuid
from datetime import datetime
from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import and_, desc, asc

from app.models.journal import JournalEntry, DecryptLog
from app.schemas.journal import JournalEntryCreate, JournalEntryUpdate
from app.core.encryption import encryption_manager, EncryptionError
from app.utils.security import hash_client_identifier


class JournalCRUD:
    """CRUD operations for journal entries with encryption."""
    
    def __init__(self):
        self.encryption_manager = encryption_manager
    
    def create_entry(
        self,
        db: Session,
        entry_data: JournalEntryCreate,
        client_identifier: Optional[str] = None
    ) -> JournalEntry:
        """
        Create a new encrypted journal entry.
        
        Args:
            db: Database session
            entry_data: Entry data to create
            client_identifier: Client identifier for logging
        
        Returns:
            Created journal entry
        """
        # Create new entry with UUID
        db_entry = JournalEntry()
        # Generate UUID before encryption
        entry_uuid = str(uuid.uuid4())
        db_entry.id = uuid.UUID(entry_uuid)
        
        try:
            # Encrypt content
            encrypted_content, content_nonce = self.encryption_manager.encrypt_entry(
                entry_data.content, entry_uuid
            )
            db_entry.encrypted_content = encrypted_content
            db_entry.encryption_nonce = content_nonce
            
            # Encrypt title if provided
            if entry_data.title:
                encrypted_title, title_nonce = self.encryption_manager.encrypt_entry(
                    entry_data.title, entry_uuid
                )
                db_entry.encrypted_title = encrypted_title
                db_entry.title_nonce = title_nonce
            
            # Encrypt tags if provided
            if entry_data.tags:
                tags_json = json.dumps(entry_data.tags)
                encrypted_tags, tags_nonce = self.encryption_manager.encrypt_entry(
                    tags_json, entry_uuid
                )
                db_entry.encrypted_tags = encrypted_tags
                db_entry.tags_nonce = tags_nonce
            
            # Encrypt content size
            content_size = str(len(entry_data.content.encode('utf-8')))
            encrypted_size, size_nonce = self.encryption_manager.encrypt_entry(
                content_size, entry_uuid
            )
            db_entry.content_size = encrypted_size
            db_entry.size_nonce = size_nonce
            
            # Create content hash for integrity
            db_entry.content_hash = hashlib.sha256(encrypted_content.encode()).hexdigest()
            
            db.add(db_entry)
            db.commit()
            db.refresh(db_entry)
            
            return db_entry
            
        except EncryptionError as e:
            db.rollback()
            raise e
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to create entry: {e}")
    
    def get_entry(self, db: Session, entry_id: UUID) -> Optional[JournalEntry]:
        """
        Get a journal entry by ID.
        
        Args:
            db: Database session
            entry_id: Entry UUID
        
        Returns:
            Journal entry or None if not found
        """
        return db.query(JournalEntry).filter(
            and_(
                JournalEntry.id == entry_id,
                JournalEntry.is_deleted == False
            )
        ).first()
    
    def get_entries(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 50,
        order_by: str = "created_at",
        descending: bool = True
    ) -> Tuple[List[JournalEntry], int]:
        """
        Get paginated list of journal entries.
        
        Args:
            db: Database session
            skip: Number of entries to skip
            limit: Maximum number of entries to return
            order_by: Field to order by
            descending: Whether to order in descending order
        
        Returns:
            Tuple of (entries, total_count)
        """
        query = db.query(JournalEntry).filter(JournalEntry.is_deleted == False)
        
        # Count total entries
        total = query.count()
        
        # Apply ordering
        order_field = getattr(JournalEntry, order_by, JournalEntry.created_at)
        if descending:
            query = query.order_by(desc(order_field))
        else:
            query = query.order_by(asc(order_field))
        
        # Apply pagination
        entries = query.offset(skip).limit(limit).all()
        
        return entries, total
    
    def update_entry(
        self,
        db: Session,
        entry_id: UUID,
        entry_data: JournalEntryUpdate
    ) -> Optional[JournalEntry]:
        """
        Update an existing journal entry.
        
        Args:
            db: Database session
            entry_id: Entry UUID
            entry_data: Updated entry data
        
        Returns:
            Updated journal entry or None if not found
        """
        db_entry = self.get_entry(db, entry_id)
        if not db_entry:
            return None
        
        entry_uuid = str(db_entry.id)
        
        try:
            # Update content if provided
            if entry_data.content is not None:
                encrypted_content, content_nonce = self.encryption_manager.encrypt_entry(
                    entry_data.content, entry_uuid
                )
                db_entry.encrypted_content = encrypted_content
                db_entry.encryption_nonce = content_nonce
                db_entry.content_hash = hashlib.sha256(encrypted_content.encode()).hexdigest()
                
                # Update content size
                content_size = str(len(entry_data.content.encode('utf-8')))
                encrypted_size, size_nonce = self.encryption_manager.encrypt_entry(
                    content_size, entry_uuid
                )
                db_entry.content_size = encrypted_size
                db_entry.size_nonce = size_nonce
            
            # Update title if provided
            if entry_data.title is not None:
                if entry_data.title:
                    encrypted_title, title_nonce = self.encryption_manager.encrypt_entry(
                        entry_data.title, entry_uuid
                    )
                    db_entry.encrypted_title = encrypted_title
                    db_entry.title_nonce = title_nonce
                else:
                    db_entry.encrypted_title = None
                    db_entry.title_nonce = None
            
            # Update tags if provided
            if entry_data.tags is not None:
                if entry_data.tags:
                    tags_json = json.dumps(entry_data.tags)
                    encrypted_tags, tags_nonce = self.encryption_manager.encrypt_entry(
                        tags_json, entry_uuid
                    )
                    db_entry.encrypted_tags = encrypted_tags
                    db_entry.tags_nonce = tags_nonce
                else:
                    db_entry.encrypted_tags = None
                    db_entry.tags_nonce = None
            
            db.commit()
            db.refresh(db_entry)
            
            return db_entry
            
        except EncryptionError as e:
            db.rollback()
            raise e
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to update entry: {e}")
    
    def delete_entry(self, db: Session, entry_id: UUID) -> bool:
        """
        Soft delete a journal entry.
        
        Args:
            db: Database session
            entry_id: Entry UUID
        
        Returns:
            True if deleted, False if not found
        """
        db_entry = self.get_entry(db, entry_id)
        if not db_entry:
            return False
        
        db_entry.is_deleted = True
        db.commit()
        return True
    
    def decrypt_entry(
        self,
        db: Session,
        entry: JournalEntry,
        access_method: str = "API",
        client_identifier: Optional[str] = None
    ) -> dict:
        """
        Decrypt a journal entry and log the access.
        
        Args:
            db: Database session
            entry: Journal entry to decrypt
            access_method: Method used to access (API, CLI, etc.)
            client_identifier: Client identifier for logging
        
        Returns:
            Decrypted entry data
        """
        entry_uuid = str(entry.id)
        success = False
        
        try:
            # Decrypt content
            content = self.encryption_manager.decrypt_entry(
                entry.encrypted_content,
                entry.encryption_nonce,
                entry_uuid
            )
            
            # Decrypt title if present
            title = None
            if entry.encrypted_title and entry.title_nonce:
                title = self.encryption_manager.decrypt_entry(
                    entry.encrypted_title,
                    entry.title_nonce,
                    entry_uuid
                )
            
            # Decrypt tags if present
            tags = None
            if entry.encrypted_tags and entry.tags_nonce:
                tags_json = self.encryption_manager.decrypt_entry(
                    entry.encrypted_tags,
                    entry.tags_nonce,
                    entry_uuid
                )
                tags = json.loads(tags_json)
            
            # Decrypt content size
            content_size = 0
            if entry.content_size and entry.size_nonce:
                size_str = self.encryption_manager.decrypt_entry(
                    entry.content_size,
                    entry.size_nonce,
                    entry_uuid
                )
                content_size = int(size_str)
            
            success = True
            
            decrypted_data = {
                "id": entry.id,
                "title": title,
                "content": content,
                "tags": tags,
                "content_size": content_size,
                "created_at": entry.created_at,
                "updated_at": entry.updated_at
            }
            
            return decrypted_data
            
        except Exception as e:
            raise EncryptionError(f"Failed to decrypt entry: {e}")
        
        finally:
            # Log the decryption attempt
            self._log_decrypt_access(
                db, entry.id, access_method, success, client_identifier
            )
    
    def _log_decrypt_access(
        self,
        db: Session,
        entry_id: UUID,
        access_method: str,
        success: bool,
        client_identifier: Optional[str] = None
    ):
        """
        Log a decryption access attempt.
        
        Args:
            db: Database session
            entry_id: Entry UUID that was accessed
            access_method: Method used to access
            success: Whether decryption was successful
            client_identifier: Client identifier for logging
        """
        try:
            log_entry = DecryptLog(
                entry_id=entry_id,
                access_method=access_method,
                success=success,
                client_identifier_hash=(
                    hash_client_identifier(client_identifier) 
                    if client_identifier else None
                )
            )
            
            db.add(log_entry)
            db.commit()
        except Exception:
            # Don't fail the main operation if logging fails
            db.rollback()


# Global CRUD instance
journal_crud = JournalCRUD()
