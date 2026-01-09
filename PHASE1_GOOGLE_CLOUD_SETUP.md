# Phase 1: Google Cloud Console Setup & Credentials

This is a **manual process** you'll do in your web browser. Follow these steps carefully.

## Prerequisites

- Google account (the one you want to upload emails to: `tan@posigen.com`)
- Web browser
- About 10-15 minutes

---

## Step 1.1: Create Google Cloud Project

1. **Go to Google Cloud Console:**
   - Visit: https://console.cloud.google.com/
   - Sign in with your Google account (`tan@posigen.com`)

2. **Create a New Project:**
   - Click the project dropdown at the top (next to "Google Cloud")
   - Click "New Project"
   - **Project name**: `mbox-uploader` (or any name you prefer)
   - **Project ID**: Will be auto-generated (e.g., `mbox-uploader-123456`)
   - Click "Create"
   - Wait for project creation (10-30 seconds)

3. **Select the Project:**
   - Make sure your new project is selected in the project dropdown
   - You should see the project name at the top

**✅ Checkpoint:** You should see your project name in the top bar.

---

## Step 1.2: Enable Gmail API

1. **Navigate to API Library:**
   - In the left sidebar, click "APIs & Services" > "Library"
   - Or go directly to: https://console.cloud.google.com/apis/library

2. **Search for Gmail API:**
   - In the search bar, type: `Gmail API`
   - Click on "Gmail API" from the results

3. **Enable the API:**
   - Click the blue "Enable" button
   - Wait for API to be enabled (5-10 seconds)
   - You should see "API enabled" message

**✅ Checkpoint:** You should see "Gmail API" with a green checkmark indicating it's enabled.

---

## Step 1.3: Configure OAuth Consent Screen

1. **Navigate to OAuth Consent Screen:**
   - In the left sidebar, click "APIs & Services" > "OAuth consent screen"
   - Or go directly to: https://console.cloud.google.com/apis/credentials/consent

2. **Choose User Type:**
   - **For personal Gmail accounts**: Select "External"
   - **For Google Workspace accounts**: Select "Internal" (if available)
   - Click "Create"

3. **Fill in App Information:**
   - **App name**: `Mbox Uploader`
   - **User support email**: Select your email (`tan@posigen.com`)
   - **App logo**: (Optional - skip for now)
   - **Application home page**: (Optional - can leave blank or use: `https://github.com/your-repo`)
   - **Application privacy policy link**: (Optional - skip for now)
   - **Application terms of service link**: (Optional - skip for now)
   - **Authorized domains**: (Optional - skip for now)
   - **Developer contact information**: Your email (`tan@posigen.com`)
   - Click "Save and Continue"

4. **Add Scopes:**
   - Click "Add or Remove Scopes"
   - In the filter box, search for: `gmail`
   - Check the box for: **`https://mail.google.com/`** (Full access to Gmail)
     - Or use: `https://www.googleapis.com/auth/gmail.modify` (Read, compose, send, and permanently delete)
   - Click "Update"
   - Click "Save and Continue"

5. **Add Test Users (if External):**
   - If you selected "External", you'll see "Test users" screen
   - Click "Add Users"
   - Enter your email: `tan@posigen.com`
   - Click "Add"
   - Click "Save and Continue"

6. **Summary:**
   - Review the summary
   - Click "Back to Dashboard"

**✅ Checkpoint:** You should see "OAuth consent screen" configured with your app name.

---

## Step 1.4: Create OAuth 2.0 Credentials

1. **Navigate to Credentials:**
   - In the left sidebar, click "APIs & Services" > "Credentials"
   - Or go directly to: https://console.cloud.google.com/apis/credentials

2. **Create OAuth Client ID:**
   - Click "+ Create Credentials" at the top
   - Select "OAuth client ID"

3. **Configure OAuth Client:**
   - **Application type**: Select "Desktop app"
   - **Name**: `mbox-uploader-desktop` (or any name)
   - Click "Create"

4. **Save Your Credentials:**
   - A popup will appear with:
     - **Your Client ID**: (long string ending in `.apps.googleusercontent.com`)
     - **Your Client Secret**: (shorter string)
   - **IMPORTANT**: Copy both values and save them securely
   - Click "OK"

5. **Download Credentials (Optional but Recommended):**
   - In the credentials list, find your OAuth 2.0 Client ID
   - Click the download icon (⬇️) on the right
   - This downloads a JSON file named: `client_secret_XXXXX.json`
   - **Save this file** - you'll need it later
   - Recommended location: `~/.mbox_uploader/client_secret.json`

**✅ Checkpoint:** You should have:
- Client ID (saved)
- Client Secret (saved)
- JSON file downloaded (optional but recommended)

---

## Step 1.5: Verify Setup

### Required Information Checklist:

- [ ] Google Cloud Project created
- [ ] Gmail API enabled
- [ ] OAuth consent screen configured
- [ ] OAuth 2.0 Client ID created (Desktop app type)
- [ ] Client ID copied/saved
- [ ] Client Secret copied/saved
- [ ] JSON file downloaded (optional)

### Your Credentials:

Save these in a secure location:

```
Client ID: [your-client-id].apps.googleusercontent.com
Client Secret: [your-client-secret]
Project ID: [your-project-id]
```

### JSON File Location:

If you downloaded the JSON file, note its location:
```
~/.mbox_uploader/client_secret.json
```

Or wherever you saved it.

---

## Step 1.6: Prepare for Phase 2

Before moving to Phase 2, make sure you have:

1. **Client Secret JSON File:**
   - If you downloaded it, move it to: `~/.mbox_uploader/client_secret.json`
   - Create the directory if needed:
     ```bash
     mkdir -p ~/.mbox_uploader
     mv ~/Downloads/client_secret_*.json ~/.mbox_uploader/client_secret.json
     ```

2. **Or Note Your Credentials:**
   - Client ID
   - Client Secret
   - (We'll create the JSON file in Phase 2 if needed)

---

## Troubleshooting

### "You don't have permission to create a project"
- Make sure you're signed in with the correct Google account
- For Google Workspace accounts, you may need admin permissions

### "OAuth consent screen not available"
- Make sure you've created a project first
- Some accounts may have restrictions

### "Can't create OAuth client ID"
- Make sure OAuth consent screen is configured first
- Wait a few minutes after creating the consent screen

### "Test users" required
- If your app is in "Testing" mode, you must add test users
- Add your own email as a test user

---

## Next Steps

Once you've completed all steps above, you're ready for **Phase 2: OAuth Client Implementation**.

You'll need:
- ✅ Client ID
- ✅ Client Secret
- ✅ JSON file (or we'll create it in Phase 2)

Let me know when you've completed Phase 1, and we'll move to Phase 2!


