#!/usr/bin/env python3
"""
Test runner script with comprehensive testing options.
"""

import sys
import subprocess
import argparse
from pathlib import Path


def run_command(cmd, description="Running command"):
    """Run a command and return success status."""
    print(f"\\n{description}...")
    print(f"Command: {cmd}")
    try:
        result = subprocess.run(cmd, shell=True, check=True)
        print(f"✓ {description} completed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ {description} failed with exit code {e.returncode}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Test runner for journaling system")
    parser.add_argument("--coverage", action="store_true", help="Run with coverage")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--security", action="store_true", help="Run security-focused tests")
    parser.add_argument("--integration", action="store_true", help="Run integration tests only")
    parser.add_argument("--unit", action="store_true", help="Run unit tests only")
    parser.add_argument("--file", help="Run specific test file")
    
    args = parser.parse_args()
    
    base_cmd = "python -m pytest"
    
    if args.file:
        cmd = f"{base_cmd} {args.file}"
    elif args.unit:
        cmd = f"{base_cmd} tests/test_encryption.py tests/test_crud.py"
    elif args.integration:
        cmd = f"{base_cmd} tests/test_api.py"
    elif args.security:
        cmd = f"{base_cmd} tests/test_encryption.py tests/test_api.py -k 'security or auth or encrypt'"
    else:
        cmd = f"{base_cmd} tests/"
    
    if args.verbose:
        cmd += " -v"
    
    if args.coverage:
        cmd += " --cov=app --cov-report=html --cov-report=term"
    
    print("Privacy-First Journaling Storage - Test Runner")
    print("=" * 50)
    
    success = run_command(cmd, "Running tests")
    
    if args.coverage and success:
        print("\\n✓ Coverage report generated in htmlcov/index.html")
    
    if success:
        print("\\n🎉 All tests passed!")
        
        # Additional security checks
        if args.security:
            print("\\nRunning additional security checks...")
            
            # Check for hardcoded secrets
            security_checks = [
                "grep -r 'password.*=' app/ || true",
                "grep -r 'secret.*=' app/ || true", 
                "grep -r 'key.*=' app/ || true"
            ]
            
            for check in security_checks:
                print(f"\\nSecurity check: {check}")
                subprocess.run(check, shell=True)
    else:
        print("\\n❌ Some tests failed!")
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
