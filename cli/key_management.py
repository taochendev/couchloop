#!/usr/bin/env python3
"""
Key management utility for the journaling system.
"""

import sys
import argparse
import getpass
from pathlib import Path

# Add the parent directory to the path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.security import generate_access_key, hash_access_key
from app.core.config import settings, get_master_key_path


def generate_new_access_key():
    """Generate and display a new access key with its hash."""
    print("Generating new access key...")
    
    access_key = generate_access_key()
    hashed_key = hash_access_key(access_key)
    
    print(f"\\nNew Access Key: {access_key}")
    print(f"\\nHashed Key (for .env): {hashed_key}")
    print("\\nIMPORTANT:")
    print("1. Store the access key securely - it cannot be recovered")
    print("2. Add the hashed key to your .env file as ACCESS_KEY_HASH")
    print("3. The plain access key is needed for CLI decryption")


def verify_access_key():
    """Verify an access key against the configured hash."""
    if not settings.access_key_hash:
        print("Error: ACCESS_KEY_HASH not configured in environment")
        return False
    
    access_key = getpass.getpass("Enter access key to verify: ")
    
    from app.utils.security import verify_access_key as verify_key
    if verify_key(access_key, settings.access_key_hash):
        print("✓ Access key is valid")
        return True
    else:
        print("✗ Access key is invalid")
        return False


def check_encryption_key():
    """Check the status of the master encryption key."""
    key_path = get_master_key_path()
    
    print(f"Master Key Path: {key_path}")
    print(f"Key Exists: {key_path.exists()}")
    
    if key_path.exists():
        print(f"Key Size: {key_path.stat().st_size} bytes")
        print(f"Key Permissions: {oct(key_path.stat().st_mode)[-3:]}")
        
        # Test key validity
        try:
            from app.core.encryption import encryption_manager
            valid = encryption_manager.verify_master_key_integrity()
            print(f"Key Valid: {valid}")
        except Exception as e:
            print(f"Key Validation Error: {e}")
    else:
        print("Key will be automatically generated on first use")


def main():
    """Main CLI function."""
    parser = argparse.ArgumentParser(
        description="Key management utility for journaling system",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate new access key
  python key_management.py --generate-access-key
  
  # Verify existing access key
  python key_management.py --verify-access-key
  
  # Check encryption key status
  python key_management.py --check-encryption-key
        """
    )
    
    parser.add_argument(
        "--generate-access-key", "-g",
        action="store_true",
        help="Generate a new access key and its hash"
    )
    
    parser.add_argument(
        "--verify-access-key", "-v",
        action="store_true", 
        help="Verify an access key against the configured hash"
    )
    
    parser.add_argument(
        "--check-encryption-key", "-c",
        action="store_true",
        help="Check the status of the master encryption key"
    )
    
    args = parser.parse_args()
    
    if not any([args.generate_access_key, args.verify_access_key, args.check_encryption_key]):
        parser.print_help()
        return 1
    
    try:
        if args.generate_access_key:
            generate_new_access_key()
        
        if args.verify_access_key:
            success = verify_access_key()
            if not success:
                return 1
        
        if args.check_encryption_key:
            check_encryption_key()
        
        return 0
        
    except KeyboardInterrupt:
        print("\\nOperation cancelled by user.")
        return 1
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
