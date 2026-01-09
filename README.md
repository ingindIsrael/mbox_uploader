# Mbox Uploader

A Python tool for uploading mbox email archive files directly to Gmail via IMAP. Preserve your email history by importing MBOX archives into Gmail with original dates, metadata, and attachments intact.

## Features

- **Dual Authentication**: Support for both Gmail App Passwords and OAuth 2.0 authentication
- **Batch Processing**: Upload multiple MBOX files in a single operation
- **Resume Support**: Checkpoint system allows resuming interrupted uploads
- **Progress Tracking**: Real-time progress bars and detailed statistics
- **Date Preservation**: Maintains original email dates when uploading
- **Folder/Label Mapping**: Automatically maps MBOX folders to Gmail labels
- **Duplicate Detection**: Skips already-processed messages
- **Error Handling**: Robust error handling with retry logic and detailed error messages
- **Dry-Run Mode**: Validate and test without actually uploading
- **Security**: Secure credential storage and path sanitization

## Installation

### Prerequisites

- Python 3.8 or higher
- Gmail account with 2-Step Verification enabled (for App Password authentication)
- For OAuth: Google Cloud Console project with Gmail API enabled

### Install from Source

```bash
# Clone the repository
git clone <repository-url>
cd mbox-uploader

# Install dependencies
pip install -r requirements.txt

# Install the package
pip install -e .
```

### Install with pip

```bash
pip install mbox-uploader
```

## Quick Start

### Using App Password (Simplest)

1. **Get your Gmail App Password** (see [Gmail App Password Setup](#gmail-app-password-setup) below)

2. **Upload your MBOX file**:
```bash
mbox-uploader archive.mbox --email your-email@gmail.com --password your-app-password
```

### Using OAuth 2.0 (More Secure)

1. **Set up OAuth credentials** (see [OAuth Setup](#oauth-20-setup) below)

2. **Upload with OAuth**:
```bash
mbox-uploader archive.mbox --email your-email@gmail.com --oauth --client-secret path/to/client_secret.json
```

## Usage

### Basic Usage

```bash
# Upload a single MBOX file
mbox-uploader archive.mbox --email your-email@gmail.com --password your-app-password

# Upload multiple MBOX files
mbox-uploader *.mbox --email your-email@gmail.com --password your-app-password

# Upload to a specific folder/label
mbox-uploader archive.mbox --email your-email@gmail.com --folder "Imported"
```

### Using Environment Variables

```bash
export GMAIL_EMAIL=your-email@gmail.com
export GMAIL_PASSWORD=your-app-password
mbox-uploader archive.mbox
```

### Configuration File

Create `~/.mbox_uploader/config.yaml`:

```yaml
email: your-email@gmail.com
password: your-app-password  # Optional if using OAuth
folder: INBOX
checkpoint: .upload_checkpoint.json

# OAuth configuration (optional)
oauth:
  client_secret_file: ~/.mbox_uploader/client_secret.json
```

### Command-Line Options

```
positional arguments:
  mbox_files            MBOX file path(s) to upload

optional arguments:
  --email EMAIL         Gmail email address (or use GMAIL_EMAIL env var)
  --password PASSWORD   Gmail app password (or use GMAIL_PASSWORD env var)
  --oauth               Use OAuth 2.0 authentication instead of password
  --client-secret PATH  Path to OAuth client secret JSON file
  --folder FOLDER       Target Gmail folder/label (default: INBOX)
  --dry-run            Validate without uploading (test mode)
  --resume PATH         Resume from checkpoint file
  --checkpoint PATH     Checkpoint file path (default: .upload_checkpoint.json)
  --verbose, -v         Verbose logging (DEBUG level)
  --log-file PATH       Log file path (optional)
  --batch-size N        Messages per batch before checkpoint save (default: 10)
  --host HOST           IMAP server hostname (default: imap.gmail.com)
  --port PORT           IMAP server port (default: 993)
```

### Dry-Run Mode

Test without uploading:

```bash
mbox-uploader archive.mbox --email your-email@gmail.com --dry-run
```

This will:
- Validate your MBOX file
- Test the Gmail connection
- Show what would be uploaded
- **NOT actually upload anything**

### Resume from Checkpoint

If upload is interrupted, resume from checkpoint:

```bash
mbox-uploader archive.mbox --email your-email@gmail.com --resume .upload_checkpoint.json
```

### Advanced Options

```bash
# Verbose logging
mbox-uploader archive.mbox --email your-email@gmail.com --verbose

# Custom log file
mbox-uploader archive.mbox --email your-email@gmail.com --log-file upload.log

# Custom checkpoint location
mbox-uploader archive.mbox --email your-email@gmail.com --checkpoint /path/to/checkpoint.json

# Custom batch size for checkpoint saves
mbox-uploader archive.mbox --email your-email@gmail.com --batch-size 50
```

## Authentication

### Gmail App Password Setup

**Recommended for most users** - Simple and straightforward.

1. **Enable 2-Step Verification**:
   - Go to [Google Account Security](https://myaccount.google.com/security)
   - Enable 2-Step Verification

2. **Generate App Password**:
   - Go to [App Passwords](https://myaccount.google.com/apppasswords)
   - Select "Mail" and your device
   - Copy the generated 16-character password
   - Use this password (not your regular Gmail password) with mbox-uploader

### OAuth 2.0 Setup

**More secure** - No password storage required.

1. **Create Google Cloud Project**:
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create a new project or select existing one

2. **Enable Gmail API**:
   - Navigate to APIs & Services > Library
   - Search for "Gmail API" and enable it

3. **Create OAuth Credentials**:
   - Go to APIs & Services > Credentials
   - Click "Create Credentials" > "OAuth client ID"
   - Application type: **Desktop app**
   - Name: `mbox-uploader-desktop`
   - Download the JSON file (client_secret_*.json)

4. **Configure OAuth Consent Screen**:
   - Go to APIs & Services > OAuth consent screen
   - Complete the setup (External for personal use)
   - Add scopes: `https://www.googleapis.com/auth/gmail.modify`

5. **Place credentials**:
   ```bash
   mkdir -p ~/.mbox_uploader
   cp client_secret_*.json ~/.mbox_uploader/client_secret.json
   ```

6. **Use OAuth**:
   ```bash
   mbox-uploader archive.mbox --email your-email@gmail.com --oauth
   ```

The first time you run with `--oauth`, you'll be prompted to authenticate in your browser. Tokens are stored securely in `~/.mbox_uploader/tokens.json`.

## Examples

### Example 1: Upload Thunderbird Archive

```bash
# Find Thunderbird MBOX files (usually in ~/.thunderbird/profile/Mail/)
mbox-uploader ~/.thunderbird/profile/Mail/Inbox \
    --email your-email@gmail.com \
    --folder "Thunderbird Archive"
```

### Example 2: Batch Upload with Progress

```bash
# Upload all MBOX files in a directory
mbox-uploader /path/to/archives/*.mbox \
    --email your-email@gmail.com \
    --folder "Archived" \
    --verbose \
    --log-file upload.log
```

### Example 3: Resume Interrupted Upload

```bash
# If upload was interrupted, resume from checkpoint
mbox-uploader large-archive.mbox \
    --email your-email@gmail.com \
    --resume .upload_checkpoint.json \
    --verbose
```

### Example 4: OAuth Authentication

```bash
# Upload using OAuth (more secure, no password needed)
mbox-uploader archive.mbox \
    --email your-email@gmail.com \
    --oauth \
    --client-secret ~/.mbox_uploader/client_secret.json
```

## Troubleshooting

### Authentication Errors

**Error**: `Authentication failed: Login failed`

**Solutions**:
- Ensure you're using a Gmail App Password, not your regular password
- Verify 2-Step Verification is enabled on your Google account
- Check that the email address is correct
- Regenerate the App Password if needed
- For OAuth: Delete `~/.mbox_uploader/tokens.json` and re-authenticate

### Connection Errors

**Error**: `Failed to connect to IMAP server`

**Solutions**:
- Check your internet connection
- Verify firewall settings allow IMAP connections
- Ensure port 993 (IMAP SSL) is not blocked
- Try using `--host imap.gmail.com --port 993` explicitly

### Message Size Errors

**Error**: `Message too large: exceeds limit of 24MB`

**Solutions**:
- Gmail has a 25MB message size limit
- Large attachments may need to be removed
- Consider splitting large messages

### Checkpoint Issues

**Error**: `Failed to load checkpoint`

**Solutions**:
- Check file permissions on checkpoint file
- Delete corrupted checkpoint file and restart
- Use `--checkpoint` to specify a different location

### Encoding Issues

**Error**: `Failed to parse MBOX file due to encoding error`

**Solutions**:
- Convert MBOX file to UTF-8 encoding
- Use a text editor to check file encoding
- Some MBOX files may need manual conversion

### OAuth Issues

**Error**: `OAuth authentication failed`

**Solutions**:
- Verify client_secret.json file is correct
- Check that Gmail API is enabled in Google Cloud Console
- Ensure OAuth consent screen is configured
- Delete `~/.mbox_uploader/tokens.json` and try again
- Verify you're using the correct email address

## Testing

Run the test suite:

```bash
# Install test dependencies
pip install -e ".[dev]"

# Run all tests
pytest tests/

# Run with coverage
pytest tests/ --cov=mbox_uploader --cov-report=html

# Run integration tests (requires Gmail credentials)
export GMAIL_EMAIL=test@gmail.com
export GMAIL_PASSWORD=app-password
pytest tests/test_integration.py -m integration
```

## Project Structure

```
mbox_uploader/
  __init__.py          # Package initialization and exceptions
  cli.py               # Command-line interface
  config.py            # Configuration management
  mbox_parser.py       # MBOX file parsing
  imap_client.py       # IMAP connection and upload
  oauth_client.py      # OAuth 2.0 authentication
  token_storage.py     # OAuth token storage
  checkpoint.py        # Upload checkpoint/resume system
  validator.py         # Validation utilities
  security.py          # Security utilities
  utils.py             # Helper functions
```

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Ensure all tests pass
6. Submit a pull request

## License

MIT License - see [LICENSE](LICENSE) file for details.
