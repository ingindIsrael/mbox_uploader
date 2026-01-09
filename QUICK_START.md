# Quick Start Guide for Your Mac

This guide is tailored to your setup at `/Users/ingvi/mbox-uploader`.

## Step 1: Install Dependencies

First, make sure you have all required packages:

```bash
cd /Users/ingvi/mbox-uploader
pip3 install -r requirements.txt
```

Or if you prefer using a virtual environment (recommended):

```bash
cd /Users/ingvi/mbox-uploader
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Step 2: Install the Tool

Install the tool so you can use the `mbox-uploader` command:

```bash
pip3 install -e .
```

This installs it in "editable" mode, so changes to the code are immediately available.

## Step 3: Get Your Gmail App Password

Before you can upload, you need a Gmail App Password:

1. Go to: https://myaccount.google.com/security
2. Enable **2-Step Verification** (if not already enabled)
3. Go to: https://myaccount.google.com/apppasswords
4. Select "Mail" and your device
5. Copy the 16-character password (looks like: `abcd efgh ijkl mnop`)

**Important**: Use this App Password, NOT your regular Gmail password.

## Step 4: Test with Dry-Run

Test the tool without actually uploading:

```bash
# Replace with your actual MBOX file path
mbox-uploader /path/to/your/archive.mbox \
    --email your-email@gmail.com \
    --password your-16-char-app-password \
    --dry-run
```

This will:
- Validate your MBOX file
- Test the Gmail connection
- Show you what would be uploaded
- **NOT actually upload anything**

## Step 5: Upload Your First MBOX File

Once dry-run works, do the actual upload:

```bash
mbox-uploader /path/to/your/archive.mbox \
    --email your-email@gmail.com \
    --password your-16-char-app-password
```

## Step 6: Monitor Progress

The tool will show:
- Progress bar with message count
- Upload rate (messages/second)
- Estimated time remaining
- Any errors encountered

## Step 7: Check Results

After upload completes, you'll see a summary:
- Total messages processed
- Successfully uploaded
- Failed (if any)
- Time taken
- Checkpoint file location

## Common Scenarios

### Upload Multiple Files

```bash
mbox-uploader file1.mbox file2.mbox file3.mbox \
    --email your-email@gmail.com \
    --password your-app-password
```

### Upload to Specific Folder/Label

```bash
mbox-uploader archive.mbox \
    --email your-email@gmail.com \
    --password your-app-password \
    --folder "My Archive"
```

### Resume Interrupted Upload

If upload gets interrupted, resume from checkpoint:

```bash
mbox-uploader archive.mbox \
    --email your-email@gmail.com \
    --password your-app-password \
    --resume .upload_checkpoint.json
```

### Use Environment Variables (More Secure)

Instead of typing password each time:

```bash
export GMAIL_EMAIL=your-email@gmail.com
export GMAIL_PASSWORD=your-app-password

mbox-uploader archive.mbox
```

## Finding MBOX Files on Mac

Common locations:

- **Thunderbird**: `~/Library/Thunderbird/Profiles/*/Mail/`
- **Apple Mail**: Usually in `~/Library/Mail/` (but may need export)
- **Exported archives**: Wherever you saved them

To find Thunderbird MBOX files:
```bash
find ~/Library/Thunderbird -name "*.mbox" -type f
```

## Troubleshooting

### "Command not found: mbox-uploader"

Make sure you installed it:
```bash
cd /Users/ingvi/mbox-uploader
pip3 install -e .
```

Or run directly:
```bash
cd /Users/ingvi/mbox-uploader
python3 -m mbox_uploader.cli archive.mbox --email ... --password ...
```

### Authentication Errors

- Make sure you're using an **App Password**, not your regular password
- Verify 2-Step Verification is enabled
- Check that the email address is correct

### Connection Errors

- Check your internet connection
- Verify firewall isn't blocking port 993
- Try: `--host imap.gmail.com --port 993`

## Next Steps

Once comfortable, you can:
- Set up a config file at `~/.mbox_uploader/config.yaml`
- Use verbose mode: `--verbose`
- Save logs: `--log-file upload.log`

