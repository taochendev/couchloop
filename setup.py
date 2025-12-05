#!/usr/bin/env python3
"""
Setup script for Privacy-First Journaling Storage
"""

import os
import sys
import subprocess
from pathlib import Path


def run_command(cmd, description):
    """Run a command and handle errors."""
    print(f"\\n{description}...")
    try:
        result = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
        print(f"✓ {description} completed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ {description} failed:")
        print(f"  Command: {cmd}")
        print(f"  Error: {e.stderr}")
        return False


def setup_environment():
    """Set up the environment for the journaling system."""
    print("Privacy-First Journaling Storage Setup")
    print("=" * 40)
    
    # Check Python version
    if sys.version_info < (3, 8):
        print("✗ Python 3.8 or higher is required")
        return False
    print(f"✓ Python {sys.version_info.major}.{sys.version_info.minor} detected")
    
    # Install dependencies
    if not run_command("pip install -r requirements.txt", "Installing dependencies"):
        return False
    
    # Create .env file if it doesn't exist
    env_file = Path(".env")
    if not env_file.exists():
        print("\\nCreating .env file...")
        env_example = Path(".env.example")
        if env_example.exists():
            env_file.write_text(env_example.read_text())
            print("✓ .env file created from template")
            print("⚠️  Please update .env with your configuration")
        else:
            print("✗ .env.example not found")
            return False
    else:
        print("✓ .env file already exists")
    
    # Generate access key
    print("\\nGenerating access key...")
    try:
        result = subprocess.run(
            [sys.executable, "cli/key_management.py", "--generate-access-key"],
            capture_output=True,
            text=True
        )
        print(result.stdout)
        print("⚠️  Please save the access key securely and update ACCESS_KEY_HASH in .env")
    except Exception as e:
        print(f"✗ Failed to generate access key: {e}")
        return False
    
    # Run tests
    print("\\nRunning tests to verify setup...")
    if not run_command("python -m pytest tests/ -v", "Running tests"):
        print("⚠️  Some tests failed - please check the configuration")
        return False
    
    print("\\n" + "=" * 40)
    print("✓ Setup completed successfully!")
    print("\\nNext steps:")
    print("1. Update ACCESS_KEY_HASH in .env file")
    print("2. (Optional) Uncomment psycopg2-binary in requirements.txt for PostgreSQL")
    print("3. Start the server: python -m app.main")
    print("4. Test with: curl http://localhost:8000/api/v1/journal/health")
    print("5. Access API docs: http://localhost:8000/docs")
    
    return True


if __name__ == "__main__":
    success = setup_environment()
    sys.exit(0 if success else 1)
