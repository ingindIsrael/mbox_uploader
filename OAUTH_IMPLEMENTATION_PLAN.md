# OAuth 2.0 Implementation Plan for mbox-uploader

## Overview

Add OAuth 2.0 authentication to replace password-based IMAP authentication. This will use Google's OAuth 2.0 flow to obtain access tokens for Gmail API/IMAP access.

## Architecture

- **OAuth Flow**: Authorization Code flow (most secure for desktop apps)
- **Token Storage**: JSON file with encrypted tokens (`~/.mbox_uploader/tokens.json`)
- **Token Refresh**: Automatic refresh using refresh token
- **IMAP Integration**: Use OAuth 2.0 access token with IMAP XOAUTH2 mechanism

---

## Phase 1: Google Cloud Console Setup & Credentials

### Step 1.1: Create Google Cloud Project
- Navigate to: https://console.cloud.google.com/
- Create new project: `mbox-uploader` (or use existing)
- Note Project ID for later use

### Step 1.2: Enable Gmail API
- Go to: APIs & Services > Library
- Search for "Gmail API"
- Click "Enable"
- Verify API is enabled in dashboard

### Step 1.3: Create OAuth 2.0 Credentials
- Go to: APIs & Services > Credentials
- Click "Create Credentials" > "OAuth client ID"
- Application type: **Desktop app**
- Name: `mbox-uploader-desktop`
- Click "Create"
- **Save credentials**:
  - Download JSON file (client_secret_*.json)
  - Note: `client_id` and `client_secret` values

### Step 1.4: Configure OAuth Consent Screen
- Go to: APIs & Services > OAuth consent screen
- User Type: **External** (for personal use) or **Internal** (for Workspace)
- App name: `Mbox Uploader`
- User support email: Your email
- Developer contact: Your email
- Scopes to add:
  - `https://www.googleapis.com/auth/gmail.modify` (read/write Gmail)
  - Or: `https://mail.google.com/` (full Gmail access)
- Add test users (if in Testing mode)
- Save and continue

### Step 1.5: Required Scopes
```
https://www.googleapis.com/auth/gmail.modify
```
Or for full access:
```
https://mail.google.com/
```

**Technical Notes:**
- `gmail.modify`: Read, compose, send, and permanently delete emails
- `mail.google.com`: Full access (may require verification for production)
- For IMAP XOAUTH2, we need at minimum: `https://mail.google.com/`

---

## Phase 2: OAuth 2.0 Client Implementation

### Step 2.1: Add Dependencies
Update `requirements.txt`:
```
google-auth>=2.23.0
google-auth-oauthlib>=1.1.0
google-auth-httplib2>=0.1.1
```

### Step 2.2: Create OAuth Client Module
File: `mbox_uploader/oauth_client.py`

**Class Structure:**
```python
class OAuthClient:
    def __init__(self, client_id, client_secret, token_file)
    def get_authorization_url() -> str
    def fetch_token(authorization_code: str) -> dict
    def refresh_access_token() -> str
    def get_valid_access_token() -> str
    def is_authenticated() -> bool
    def authenticate() -> None  # Interactive flow
```

**Key Methods:**
- `get_authorization_url()`: Generate OAuth authorization URL
- `fetch_token()`: Exchange authorization code for tokens
- `refresh_access_token()`: Use refresh token to get new access token
- `get_valid_access_token()`: Get valid token (refresh if needed)

### Step 2.3: Token Storage
File: `mbox_uploader/token_storage.py`

**Token File Format** (`~/.mbox_uploader/tokens.json`):
```json
{
    "access_token": "...",
    "refresh_token": "...",
    "token_uri": "https://oauth2.googleapis.com/token",
    "client_id": "...",
    "client_secret": "...",
    "scopes": ["https://mail.google.com/"],
    "expiry": "2024-01-07T13:00:00Z"
}
```

**Security Considerations:**
- Store tokens in user's home directory (not project directory)
- File permissions: 600 (read/write owner only)
- Consider encryption for sensitive environments (optional)

**Implementation:**
- `save_tokens(tokens: dict) -> None`
- `load_tokens() -> dict | None`
- `delete_tokens() -> None`
- `token_expired() -> bool`

### Step 2.4: OAuth Flow Implementation

**Authorization Flow:**
1. Generate authorization URL with:
   - `client_id`
   - `redirect_uri`: `urn:ietf:wg:oauth:2.0:oob` (out-of-band for desktop)
   - `scope`: `https://mail.google.com/`
   - `response_type`: `code`
   - `access_type`: `offline` (to get refresh token)
   - `prompt`: `consent` (force consent screen to get refresh token)

2. User opens URL in browser
3. User grants permissions
4. Google redirects to `urn:ietf:wg:oauth:2.0:oob` with authorization code
5. User copies code from browser
6. Exchange code for tokens:
   - POST to `https://oauth2.googleapis.com/token`
   - Parameters: `code`, `client_id`, `client_secret`, `redirect_uri`, `grant_type=authorization_code`

**Token Refresh Flow:**
1. Check if access token expired
2. If expired, use refresh token:
   - POST to `https://oauth2.googleapis.com/token`
   - Parameters: `refresh_token`, `client_id`, `client_secret`, `grant_type=refresh_token`
3. Update stored tokens with new access token

---

## Phase 3: IMAP XOAUTH2 Integration

### Step 3.1: XOAUTH2 Mechanism
IMAP XOAUTH2 uses SASL authentication with OAuth 2.0 tokens.

**Authentication String Format:**
```
user=user@example.com^Aauth=Bearer ACCESS_TOKEN^A^A
```
Where `^A` is ASCII character 0x01 (SOH - Start of Header)

**Base64 Encoding:**
- Encode the authentication string
- Use in IMAP AUTHENTICATE command

### Step 3.2: Modify ImapUploader Class
File: `mbox_uploader/imap_client.py`

**Changes:**
1. Add OAuth support to `__init__`:
   ```python
   def __init__(self, email, password=None, oauth_token=None, ...)
   ```

2. Modify `connect()` method:
   - If `oauth_token` provided, use XOAUTH2
   - If `password` provided, use traditional LOGIN (backward compatible)

3. Add `_authenticate_xoauth2()` method:
   ```python
   def _authenticate_xoauth2(self, email: str, access_token: str) -> None:
       # Build XOAUTH2 string
       # Encode to base64
       # Use IMAP AUTHENTICATE command
   ```

**IMAP XOAUTH2 Implementation:**
```python
import base64

auth_string = f"user={email}\x01auth=Bearer {access_token}\x01\x01"
auth_bytes = base64.b64encode(auth_string.encode('utf-8'))
typ, data = self.imap.authenticate('XOAUTH2', lambda x: auth_bytes)
```

### Step 3.3: Error Handling
- Handle `[AUTHENTICATIONFAILED]` for expired tokens
- Auto-refresh token and retry
- Handle `[ALERT]` responses from IMAP

---

## Phase 4: CLI Integration

### Step 4.1: Update CLI Arguments
File: `mbox_uploader/cli.py`

**New Arguments:**
- `--oauth`: Use OAuth 2.0 authentication (flag)
- `--client-secret`: Path to OAuth client secret JSON file
- Remove `--password` requirement when `--oauth` is used

**Argument Logic:**
```python
if args.oauth:
    # Use OAuth flow
    oauth_client = OAuthClient.from_config(args.client_secret)
    if not oauth_client.is_authenticated():
        oauth_client.authenticate()  # Interactive
    access_token = oauth_client.get_valid_access_token()
    uploader = ImapUploader(email=args.email, oauth_token=access_token)
else:
    # Use password (existing flow)
    uploader = ImapUploader(email=args.email, password=args.password)
```

### Step 4.2: Interactive OAuth Flow
When `--oauth` is used and not authenticated:

1. Generate authorization URL
2. Print URL to user
3. Open URL in default browser (optional)
4. Prompt user: "Enter authorization code: "
5. Read code from stdin
6. Exchange code for tokens
7. Save tokens
8. Continue with upload

**User Experience:**
```
ℹ OAuth authentication required
ℹ Opening browser for authentication...
ℹ If browser doesn't open, visit:
   https://accounts.google.com/o/oauth2/auth?...
ℹ Enter authorization code: [user input]
✓ Authentication successful! Tokens saved.
```

### Step 4.3: Configuration File Support
Update `mbox_uploader/config.py`:

**Config File Format** (`~/.mbox_uploader/config.yaml`):
```yaml
oauth:
  client_id: "your-client-id.apps.googleusercontent.com"
  client_secret: "your-client-secret"
  token_file: "~/.mbox_uploader/tokens.json"
```

Or use client secret JSON file path:
```yaml
oauth:
  client_secret_file: "~/.mbox_uploader/client_secret.json"
```

---

## Phase 5: Token Management & Refresh

### Step 5.1: Automatic Token Refresh
- Check token expiry before each IMAP operation
- Refresh automatically if expired
- Retry failed operations after refresh

**Implementation in ImapUploader:**
```python
def _ensure_valid_token(self):
    if self.oauth_client and self.oauth_client.token_expired():
        self.oauth_client.refresh_access_token()
        # Re-authenticate with new token
        self._authenticate_xoauth2(self.email, self.oauth_client.get_valid_access_token())
```

### Step 5.2: Token Expiry Handling
- Store token expiry time
- Check before use: `datetime.now() < token_expiry`
- Refresh with 5-minute buffer (refresh 5 min before expiry)

### Step 5.3: Error Recovery
- Catch `[AUTHENTICATIONFAILED]` errors
- Attempt token refresh
- Retry operation
- If refresh fails, prompt for re-authentication

---

## Phase 6: Testing & Validation

### Step 6.1: Unit Tests
File: `tests/test_oauth_client.py`

**Test Cases:**
- Token storage/loading
- Token expiry detection
- Token refresh flow
- Authorization URL generation
- Token exchange

### Step 6.2: Integration Tests
- Full OAuth flow (with mock server)
- IMAP XOAUTH2 authentication
- Token refresh during upload
- Error handling

### Step 6.3: Manual Testing
1. Test OAuth flow end-to-end
2. Test token persistence
3. Test token refresh
4. Test with expired tokens
5. Test error scenarios

---

## Phase 7: Documentation & User Guide

### Step 7.1: Update README
- OAuth 2.0 setup instructions
- Google Cloud Console setup guide
- OAuth vs password comparison
- Troubleshooting OAuth issues

### Step 7.2: Update QUICK_START.md
- Add OAuth setup steps
- Update authentication section
- Add OAuth examples

### Step 7.3: Error Messages
- Clear instructions for OAuth setup
- Helpful error messages for common issues
- Links to Google Cloud Console

---

## Technical Implementation Details

### OAuth 2.0 Endpoints
- **Authorization**: `https://accounts.google.com/o/oauth2/auth`
- **Token**: `https://oauth2.googleapis.com/token`
- **Revoke**: `https://oauth2.googleapis.com/revoke`

### Required Libraries
```python
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.exceptions import RefreshError
```

### IMAP XOAUTH2 Protocol
- SASL mechanism: `XOAUTH2`
- Format: `user=EMAIL\x01auth=Bearer TOKEN\x01\x01`
- Base64 encode before sending
- IMAP command: `AUTHENTICATE XOAUTH2 <base64-string>`

### Token Lifecycle
1. **Initial**: Get access_token + refresh_token via authorization code
2. **Use**: Access token valid for ~1 hour
3. **Refresh**: Use refresh_token to get new access_token
4. **Expiry**: Refresh token may expire (rare, but possible)
5. **Re-auth**: If refresh fails, user must re-authenticate

---

## Security Considerations

1. **Token Storage**:
   - Store in user's home directory
   - Set file permissions: `0o600` (owner read/write only)
   - Never commit tokens to git

2. **Client Secret**:
   - Can be stored in config file (less secure)
   - Or require user to provide path to JSON file (more secure)
   - Never log client secret

3. **Token Handling**:
   - Never log access tokens
   - Clear tokens from memory when done
   - Support token revocation

4. **Scope Minimization**:
   - Use minimum required scopes
   - `gmail.modify` instead of `mail.google.com` if possible

---

## Migration Path

### Backward Compatibility
- Keep password-based authentication as fallback
- Use OAuth when `--oauth` flag is provided
- Default to password if OAuth not specified (for existing users)

### User Migration
1. Existing users continue using passwords (if it works)
2. New users or users with auth issues use OAuth
3. Eventually deprecate password auth (optional)

---

## Implementation Order

1. **Phase 1**: Google Cloud setup (user does manually)
2. **Phase 2**: OAuth client implementation
3. **Phase 3**: IMAP XOAUTH2 integration
4. **Phase 4**: CLI integration
5. **Phase 5**: Token management
6. **Phase 6**: Testing
7. **Phase 7**: Documentation

Each phase can be implemented and tested independently before moving to the next.

