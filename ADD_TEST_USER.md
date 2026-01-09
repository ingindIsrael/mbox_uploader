# Add Test User to OAuth App

Your OAuth app is in "Testing" mode, so you need to add your email as a test user.

## Quick Steps

1. **Go to OAuth Consent Screen (New Interface):**
   - If you're in the old interface: Visit https://console.cloud.google.com/apis/credentials/consent
   - If you're in the new interface (Google Auth Platform):
     - Click "APIs & Services" in the main left sidebar (not the Google Auth Platform sidebar)
     - Then click "OAuth consent screen"
   - OR if redirected to "Google Auth Platform":
     - In the left sidebar under "Google Auth Platform", click **"Audience"**
     - This is where test users are managed in the new interface

2. **Find "Test users" section:**
   - Scroll down to find the section labeled "Test users"
   - Click the **"+ ADD USERS"** button

3. **Add Your Email:**
   - Enter the email address you want to use:
     - `tanexportposigen@gmail.com` (the one shown in the error)
     - OR `tantrasferposigen@gmail.com` (the one we've been using)
   - **Important:** Use the **exact email** you'll authenticate with
   - Click **"ADD"**

4. **Save:**
   - The email should appear in the test users list
   - No need to click anything else - it's saved automatically

5. **Try Again:**
   - Close the browser window with the error
   - Run the mbox-uploader command again

## Which Email Should I Use?

**Use the email that matches your MBOX file:**
- If your MBOX file is for `tan@posigen.com`, use that
- If you have a Gmail account, use that Gmail address
- **The email in the error (`tanexportposigen@gmail.com`) is the one trying to authenticate**

**Recommendation:** Add **both emails** as test users if you're not sure:
- `tanexportposigen@gmail.com`
- `tantrasferposigen@gmail.com`
- `tan@posigen.com` (if that's the account you're using)

## After Adding Test User

Once you've added the test user:

1. **Wait 1-2 minutes** (sometimes takes a moment to propagate)
2. **Close any open OAuth error pages**
3. **Run the command again:**
   ```bash
   mbox-uploader "/Users/ingvi/Downloads/tan@ export/tan@posigen.com gmail/tan@posigen_export_gmail--tan@posigen.com-tmqj7u.mbox" \
       --email tanexportposigen@gmail.com \
       --oauth \
       --dry-run
   ```

## Still Getting Error?

If you still get "access_denied" after adding the test user:

1. **Check the email matches exactly:**
   - The email in Google Cloud Console must match the email you're using in `--email`
   - Case doesn't matter, but spelling must be exact

2. **Wait a few minutes:**
   - Sometimes Google takes a few minutes to update

3. **Check you're in the right project:**
   - Make sure you're editing the OAuth consent screen for the **"tan-transfer"** project
   - The project name should match your `client_secret.json` file

