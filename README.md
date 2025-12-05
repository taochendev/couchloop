# Privacy-First Journaling Storage

A secure journaling backend that prioritizes privacy through encryption-at-rest, UUID-only identities, and comprehensive audit logging.

## Features

- **Privacy-First Design**: UUID-only identities with no sequential IDs
- **Encryption at Rest**: AES-256-GCM encryption for all journal content
- **Secure API**: RESTful CRUD operations with FastAPI
- **CLI Decrypt Tool**: Secure command-line tool with access key authentication
- **Audit Logging**: Complete audit trail of all decryption events
- **Threat Modeling**: Comprehensive security analysis and mitigations

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   FastAPI App   │    │  CLI Decrypt    │    │   Database      │
│                 │    │      Tool       │    │                 │
│ • CRUD APIs     │    │ • Access Key    │    │ • Encrypted     │
│ • Encryption    │◄──►│   Auth          │◄──►│   Content       │
│ • Validation    │    │ • Audit Logs    │    │ • UUID Keys     │
│ • Auth          │    │ • Secure Ops    │    │ • Audit Trail   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## Quick Start

### 1. Installation

```bash
# Clone repository
git clone <repository-url>
cd couchloop

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Setup

```bash
# Copy environment template
cp .env.example .env

# Generate access key and master key
python cli/key_management.py --generate-access-key

# Update .env with the generated hashed key
# ACCESS_KEY_HASH=<generated_hash_here>
```

### 3. Database Setup

```bash
# The SQLite database and encryption keys will be auto-created on first run
# For PostgreSQL, uncomment psycopg2-binary in requirements.txt and update DATABASE_URL in .env

# Start the API server
python -m app.main

# Or with uvicorn for development
python -m uvicorn app.main:app --reload
```

### 4. Basic Usage

```bash
# Create a journal entry
curl -X POST "http://localhost:8000/api/v1/journal/entries" \\
     -H "Content-Type: application/json" \\
     -d '{
       "title": "My First Entry",
       "content": "This is my private journal entry",
       "tags": ["personal", "thoughts"]
     }'

# List entries (encrypted)
curl "http://localhost:8000/api/v1/journal/entries"

# Decrypt entries using CLI tool
python cli/decrypt_tool.py --decrypt <entry-uuid>
```

## API Documentation

### Endpoints

- `GET /api/v1/journal/health` - Health check
- `POST /api/v1/journal/entries` - Create entry
- `GET /api/v1/journal/entries` - List entries (paginated)
- `GET /api/v1/journal/entries/{id}` - Get specific entry
- `PUT /api/v1/journal/entries/{id}` - Update entry
- `DELETE /api/v1/journal/entries/{id}` - Soft delete entry
- `POST /api/v1/journal/decrypt` - Decrypt entries (requires access key)

### Example API Usage

```bash
# Create entry
curl -X POST "http://localhost:8000/api/v1/journal/entries" \\
     -H "Content-Type: application/json" \\
     -d '{
       "title": "Daily Reflection",
       "content": "Today I learned about secure storage...",
       "tags": ["learning", "security"]
     }'

# Get paginated entries
curl "http://localhost:8000/api/v1/journal/entries?page=1&size=10"

# Decrypt entries via API
curl -X POST "http://localhost:8000/api/v1/journal/decrypt" \\
     -H "Content-Type: application/json" \\
     -d '{
       "access_key": "your-access-key",
       "entry_ids": ["uuid1", "uuid2"]
     }'
```

## CLI Tools

### Decrypt Tool

```bash
# List available entries
python cli/decrypt_tool.py --list

# Decrypt single entry
python cli/decrypt_tool.py --decrypt <entry-uuid>

# Decrypt multiple entries with JSON output
python cli/decrypt_tool.py --decrypt uuid1 uuid2 --format json

# Use access key from environment
JOURNAL_ACCESS_KEY=mykey python cli/decrypt_tool.py --decrypt <entry-uuid>
```

### Key Management

```bash
# Generate new access key
python cli/key_management.py --generate-access-key

# Verify access key
python cli/key_management.py --verify-access-key

# Check encryption key status
python cli/key_management.py --check-encryption-key
```

## Security Features

### Encryption

- **Algorithm**: AES-256-GCM for authenticated encryption
- **Key Management**: 256-bit master key auto-generated and stored securely
- **Nonce Handling**: Unique nonce per encryption operation
- **Associated Data**: Entry UUID used as associated data for integrity

### Access Control

- **Access Keys**: Bcrypt-hashed keys for CLI decryption
- **Audit Logging**: All decryption attempts logged with metadata
- **Client Identification**: Hashed client identifiers for privacy

### Data Protection

- **UUID-Only IDs**: No sequential identifiers that could leak information
- **Soft Deletion**: Entries marked as deleted, not physically removed
- **Content Integrity**: SHA-256 hashes for tamper detection

## Threat Model

### Assets
- **Journal Entries**: Personal and potentially sensitive text content
- **Metadata**: Entry titles, tags, timestamps, and relationships
- **Encryption Keys**: Master encryption key and access keys
- **Audit Logs**: Decryption access patterns and client information

### Threat Actors

#### External Attackers
- **Capabilities**: Network access, potential database access
- **Motivations**: Data theft, privacy violation, blackmail
- **Mitigations**: Encryption at rest, access key requirements, audit logging

#### Malicious Insiders
- **Capabilities**: System access, database access, potential key access
- **Motivations**: Data theft, privacy violation, corporate espionage
- **Mitigations**: Key segregation, audit logging, access controls

#### State Actors
- **Capabilities**: Advanced persistent threats, potential infrastructure compromise
- **Motivations**: Mass surveillance, political intelligence
- **Mitigations**: Strong encryption, forward secrecy considerations, audit trails

### Attack Vectors & Mitigations

#### 1. Database Compromise
**Risk**: Attacker gains direct database access
- **Impact**: HIGH - Access to encrypted journal entries
- **Mitigations**:
  - All content encrypted with AES-256-GCM
  - Master key stored separately from database
  - UUID-only identities prevent enumeration
  - Content hashes detect tampering

#### 2. API Exploitation
**Risk**: Vulnerabilities in web application layer
- **Impact**: MEDIUM - Potential unauthorized entry creation/modification
- **Mitigations**:
  - Input validation and sanitization
  - Rate limiting and authentication
  - Secure coding practices
  - Regular security testing

#### 3. Key Compromise
**Risk**: Master encryption key or access keys compromised
- **Impact**: CRITICAL - Full data decryption capability
- **Mitigations**:
  - Key file permissions restricted to owner only
  - Access keys hashed with bcrypt
  - Audit logging of all key usage
  - Key rotation procedures (manual)

#### 4. Side-Channel Attacks
**Risk**: Information leakage through metadata or timing
- **Impact**: LOW-MEDIUM - Pattern analysis, timing correlation
- **Mitigations**:
  - Encrypted metadata (titles, tags, content size)
  - Constant-time operations where possible
  - Minimal metadata exposure in logs

#### 5. Denial of Service
**Risk**: Service availability attacks
- **Impact**: MEDIUM - Service disruption
- **Mitigations**:
  - Rate limiting and input validation
  - Resource monitoring and alerting
  - Graceful error handling

#### 6. Physical Access
**Risk**: Physical access to server or storage
- **Impact**: HIGH - Potential key and data access
- **Mitigations**:
  - Disk encryption at OS level (recommended)
  - Secure key file permissions
  - Physical security controls (environmental)

#### 7. Supply Chain Attacks
**Risk**: Compromised dependencies or build pipeline
- **Impact**: VARIABLE - Potential code injection or backdoors
- **Mitigations**:
  - Dependency version pinning
  - Regular security updates
  - Code review and static analysis

### Security Assumptions

1. **Operating System Security**: Assumes OS provides adequate file system security
2. **Network Security**: Assumes HTTPS termination and network security controls
3. **Access Key Security**: Assumes users store access keys securely
4. **Physical Security**: Assumes appropriate physical security for servers
5. **Dependency Trust**: Assumes Python ecosystem security and integrity

### Security Recommendations

#### Deployment Security
1. **Use HTTPS**: Always deploy behind HTTPS termination (nginx, Apache, etc.)
2. **File Permissions**: Ensure master.key and .env files have restricted permissions (600)
3. **OS Hardening**: Follow OS security hardening guidelines
4. **Monitoring**: Implement security monitoring and alerting
5. **Backups**: Secure, encrypted backup procedures for database and key files

#### Operational Security
1. **Key Rotation**: Establish regular access key rotation procedures
2. **Audit Review**: Regular review of decrypt audit logs
3. **Access Control**: Limit access key distribution
4. **Incident Response**: Establish security incident procedures
5. **Updates**: Regular security updates and patching

#### Development Security
1. **Code Review**: All code changes reviewed for security
2. **Testing**: Comprehensive security testing including edge cases
3. **Static Analysis**: Regular static code analysis
4. **Dependency Management**: Regular dependency security audits

## Configuration

### Environment Variables

```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/journaling_db

# Security
MASTER_KEY_PATH=./master.key
ACCESS_KEY_HASH=your_bcrypt_hashed_access_key

# API
SECRET_KEY=your-secret-key-for-jwt
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Logging
DECRYPT_LOG_FILE=./decrypt_audit.log

# Environment
ENVIRONMENT=production
DEBUG=false
```

### Database Support

- **SQLite**: Default for local development and production (no setup required)
- **PostgreSQL**: Optional for larger deployments (uncomment psycopg2-binary in requirements.txt)
- **Other**: Any SQLAlchemy-supported database

## Testing

```bash
# Install test dependencies
pip install -r requirements.txt

# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test categories
pytest tests/test_encryption.py  # Encryption tests
pytest tests/test_api.py         # API tests
pytest tests/test_crud.py        # CRUD operation tests
```

## Performance Considerations

- **Encryption Overhead**: ~5-10% performance impact for encrypt/decrypt
- **Database Indexing**: Optimized for UUID and timestamp queries
- **Memory Usage**: Keys cached in memory for performance
- **SQLite Performance**: Suitable for single-user or small team usage
- **Scalability**: For high-volume usage, consider PostgreSQL backend

## Compliance Notes

- **GDPR**: UUID-only design supports data minimization principles
- **Data Retention**: Soft deletion supports retention policies
- **Audit Requirements**: Comprehensive audit logging available
- **Encryption Standards**: Uses NIST-approved AES-256-GCM

## Limitations

1. **Key Recovery**: No key recovery mechanism - lost keys mean lost data
2. **Search Capability**: No encrypted search capability (by design)
3. **Real-time Sync**: No built-in real-time synchronization
4. **Key Rotation**: Manual key rotation process required
5. **Backup Encryption**: Database backups contain encrypted data but keys stored separately

## Contributing

1. Fork the repository
2. Create a feature branch
3. Implement changes with tests
4. Run security analysis
5. Submit pull request

## License

[Specify your license here]

## Support

For security issues, please follow responsible disclosure:
1. Do not open public issues for security vulnerabilities
2. Email security concerns to [security-email]
3. Allow reasonable time for response and fixing
4. Coordinate public disclosure timing
