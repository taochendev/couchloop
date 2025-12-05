#!/usr/bin/env python3
"""
Secure CLI decrypt tool for journal entries.

This tool requires an access key and logs all decrypt events.
"""

import os
import sys
import json
import argparse
import getpass
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from uuid import UUID

# Add the parent directory to the path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from app.core.database import SessionLocal, create_tables
from app.core.config import settings
from app.crud.journal import journal_crud
from app.utils.security import verify_access_key, hash_client_identifier
from app.core.encryption import EncryptionError


class DecryptTool:
    """Secure CLI decrypt tool."""
    
    def __init__(self):
        self.db_session: Optional[Session] = None
        self.access_key: Optional[str] = None
        self.log_file = Path(settings.decrypt_log_file)
    
    def setup_database(self):
        """Initialize database connection."""
        try:
            create_tables()
            self.db_session = SessionLocal()
            return True
        except Exception as e:
            self.log_error(f"Database connection failed: {e}")
            return False
    
    def cleanup(self):
        """Clean up resources."""
        if self.db_session:
            self.db_session.close()
    
    def authenticate(self, access_key: Optional[str] = None) -> bool:
        """
        Authenticate user with access key.
        
        Args:
            access_key: Optional access key, will prompt if not provided
        
        Returns:
            True if authentication successful
        """
        if not settings.access_key_hash:
            self.log_error("Access key not configured in system")
            return False
        
        if access_key is None:
            access_key = getpass.getpass("Enter access key: ")
        
        if verify_access_key(access_key, settings.access_key_hash):
            self.access_key = access_key
            self.log_audit("Authentication successful")
            return True
        else:
            self.log_audit("Authentication failed")
            self.log_error("Invalid access key")
            return False
    
    def decrypt_entry(self, entry_id: str, output_format: str = "text") -> bool:
        """
        Decrypt a single journal entry.
        
        Args:
            entry_id: UUID string of the entry
            output_format: Output format (text, json)
        
        Returns:
            True if successful
        """
        try:
            entry_uuid = UUID(entry_id)
        except ValueError:
            self.log_error(f"Invalid UUID format: {entry_id}")
            return False
        
        try:
            # Get entry from database
            entry = journal_crud.get_entry(self.db_session, entry_uuid)
            if not entry:
                self.log_error(f"Entry not found: {entry_id}")
                return False
            
            # Decrypt entry
            client_id = f"CLI:{os.getlogin()}@{os.environ.get('COMPUTERNAME', 'unknown')}"
            decrypted_data = journal_crud.decrypt_entry(
                self.db_session, entry, "CLI", client_id
            )
            
            # Output decrypted data
            if output_format == "json":
                self._output_json(decrypted_data)
            else:
                self._output_text(decrypted_data)
            
            self.log_audit(f"Successfully decrypted entry: {entry_id}")
            return True
            
        except EncryptionError as e:
            self.log_error(f"Decryption failed for {entry_id}: {e}")
            return False
        except Exception as e:
            self.log_error(f"Unexpected error decrypting {entry_id}: {e}")
            return False
    
    def decrypt_multiple_entries(self, entry_ids: List[str], output_format: str = "text") -> int:
        """
        Decrypt multiple journal entries.
        
        Args:
            entry_ids: List of UUID strings
            output_format: Output format (text, json)
        
        Returns:
            Number of successfully decrypted entries
        """
        successful = 0
        
        for entry_id in entry_ids:
            if self.decrypt_entry(entry_id, output_format):
                successful += 1
                if output_format == "text" and len(entry_ids) > 1:
                    print("\\n" + "="*50 + "\\n")
        
        return successful
    
    def list_entries(self, limit: int = 20) -> bool:
        """
        List available journal entries (encrypted metadata only).
        
        Args:
            limit: Maximum number of entries to show
        
        Returns:
            True if successful
        """
        try:
            entries, total = journal_crud.get_entries(self.db_session, 0, limit)
            
            print(f"\\nFound {total} total entries (showing first {len(entries)}):\\n")
            print(f"{'Entry ID':<38} {'Created':<20} {'Updated':<20}")
            print("-" * 78)
            
            for entry in entries:
                created = entry.created_at.strftime("%Y-%m-%d %H:%M:%S")
                updated = entry.updated_at.strftime("%Y-%m-%d %H:%M:%S")
                print(f"{entry.id!s:<38} {created:<20} {updated:<20}")
            
            if total > limit:
                print(f"\\n... and {total - limit} more entries")
            
            self.log_audit(f"Listed {len(entries)} entries")
            return True
            
        except Exception as e:
            self.log_error(f"Failed to list entries: {e}")
            return False
    
    def _output_text(self, data: dict):
        """Output decrypted data in human-readable text format."""
        print(f"\\nEntry ID: {data['id']}")
        print(f"Created: {data['created_at']}")
        print(f"Updated: {data['updated_at']}")
        print(f"Size: {data['content_size']} bytes")
        
        if data['title']:
            print(f"Title: {data['title']}")
        
        if data['tags']:
            print(f"Tags: {', '.join(data['tags'])}")
        
        print(f"\\nContent:\\n{'-' * 40}")
        print(data['content'])
        print('-' * 40)
    
    def _output_json(self, data: dict):
        """Output decrypted data in JSON format."""
        # Convert UUID and datetime objects for JSON serialization
        json_data = {
            "id": str(data['id']),
            "title": data['title'],
            "content": data['content'],
            "tags": data['tags'],
            "content_size": data['content_size'],
            "created_at": data['created_at'].isoformat(),
            "updated_at": data['updated_at'].isoformat()
        }
        print(json.dumps(json_data, indent=2))
    
    def log_audit(self, message: str):
        """Log audit events to file."""
        try:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().isoformat()
            user = os.getlogin()
            hostname = os.environ.get('COMPUTERNAME', 'unknown')
            
            log_entry = f"[{timestamp}] USER:{user} HOST:{hostname} {message}\\n"
            
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
        except Exception:
            # Don't fail the operation if logging fails
            pass
    
    def log_error(self, message: str):
        """Log error message and print to stderr."""
        self.log_audit(f"ERROR: {message}")
        print(f"Error: {message}", file=sys.stderr)


def main():
    """Main CLI function."""
    parser = argparse.ArgumentParser(
        description="Secure CLI decrypt tool for journal entries",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List available entries
  python decrypt_tool.py --list
  
  # Decrypt a single entry
  python decrypt_tool.py --decrypt 12345678-1234-5678-9abc-123456789012
  
  # Decrypt multiple entries with JSON output
  python decrypt_tool.py --decrypt id1 id2 id3 --format json
  
  # Decrypt with access key from environment
  JOURNAL_ACCESS_KEY=mykey python decrypt_tool.py --decrypt entry_id
        """
    )
    
    parser.add_argument(
        "--decrypt", "-d",
        nargs="+",
        metavar="ENTRY_ID",
        help="Decrypt one or more journal entries by UUID"
    )
    
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="List available journal entries (metadata only)"
    )
    
    parser.add_argument(
        "--format", "-f",
        choices=["text", "json"],
        default="text",
        help="Output format for decrypted content (default: text)"
    )
    
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Limit number of entries when listing (default: 20)"
    )
    
    parser.add_argument(
        "--access-key", "-k",
        help="Access key for decryption (will prompt if not provided)"
    )
    
    args = parser.parse_args()
    
    if not args.decrypt and not args.list:
        parser.print_help()
        return 1
    
    # Initialize decrypt tool
    tool = DecryptTool()
    
    try:
        # Setup database
        if not tool.setup_database():
            return 1
        
        # Authenticate
        access_key = args.access_key or os.getenv("JOURNAL_ACCESS_KEY")
        if not tool.authenticate(access_key):
            return 1
        
        # Execute requested action
        if args.list:
            success = tool.list_entries(args.limit)
            return 0 if success else 1
        
        if args.decrypt:
            successful = tool.decrypt_multiple_entries(args.decrypt, args.format)
            total = len(args.decrypt)
            
            if successful == total:
                print(f"\\nSuccessfully decrypted {successful} entries.")
                return 0
            else:
                print(f"\\nDecrypted {successful}/{total} entries.", file=sys.stderr)
                return 1
    
    except KeyboardInterrupt:
        print("\\nOperation cancelled by user.", file=sys.stderr)
        tool.log_audit("Operation cancelled by user")
        return 1
    except Exception as e:
        tool.log_error(f"Unexpected error: {e}")
        return 1
    finally:
        tool.cleanup()


if __name__ == "__main__":
    sys.exit(main())
