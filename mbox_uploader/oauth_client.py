"""
OAuth 2.0 client for Gmail authentication.
"""

import json
import sys
from pathlib import Path
from typing import Optional, Dict
from urllib.parse import urlencode

try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.exceptions import RefreshError
    HAS_GOOGLE_AUTH = True
except ImportError:
    HAS_GOOGLE_AUTH = False

from .token_storage import TokenStorage

logger = None
try:
    import logging
    logger = logging.getLogger(__name__)
except ImportError:
    pass


def _open_browser_incognito(url: str) -> None:
    """
    Open URL in browser incognito/private mode.
    
    Args:
        url: URL to open
    """
    import subprocess
    import platform
    import webbrowser
    
    system = platform.system()
    
    try:
        if system == 'Darwin':  # macOS
            # Try Chrome first, then Safari
            try:
                subprocess.Popen([
                    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
                    '--incognito',
                    url
                ])
                return
            except Exception:
                try:
                    # Safari private browsing (requires AppleScript)
                    subprocess.run([
                        'osascript', '-e',
                        f'tell application "Safari" to make new document with properties {{URL:"{url}"}}',
                        '-e', 'tell application "System Events" to keystroke "p" using {command down, shift down}'
                    ])
                    return
                except Exception:
                    pass
        
        elif system == 'Linux':
            # Try Chrome/Chromium
            try:
                subprocess.Popen(['google-chrome', '--incognito', url])
                return
            except Exception:
                try:
                    subprocess.Popen(['chromium', '--incognito', url])
                    return
                except Exception:
                    pass
        
        elif system == 'Windows':
            # Chrome incognito
            try:
                subprocess.Popen([
                    'chrome.exe', '--incognito', url
                ])
                return
            except Exception:
                pass
        
        # Fallback to regular browser
        webbrowser.open(url)
        
    except Exception as e:
        if logger:
            logger.warning(f"Failed to open incognito browser: {e}")
        # Fallback to regular browser
        webbrowser.open(url)


class OAuthClient:
    """OAuth 2.0 client for Gmail authentication."""
    
    # Gmail API scopes
    SCOPES = ['https://mail.google.com/']
    
    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        client_secret_file: Optional[str] = None,
        token_file: Optional[str] = None
    ):
        """
        Initialize OAuth client.
        
        Args:
            client_id: OAuth client ID
            client_secret: OAuth client secret
            client_secret_file: Path to client secret JSON file (alternative to client_id/secret)
            token_file: Path to token storage file
        """
        if not HAS_GOOGLE_AUTH:
            raise ImportError(
                "Google Auth libraries not installed. "
                "Install with: pip install google-auth google-auth-oauthlib google-auth-httplib2"
            )
        
        self.client_id = client_id
        self.client_secret = client_secret
        self.client_secret_file = client_secret_file
        self.token_storage = TokenStorage(token_file)
        self.credentials: Optional[Credentials] = None
        
        # Load existing credentials if available
        self._load_credentials()
    
    @classmethod
    def from_config_file(cls, config_file: str, token_file: Optional[str] = None) -> 'OAuthClient':
        """
        Create OAuth client from config file.
        
        Args:
            config_file: Path to config file (YAML or JSON)
            token_file: Path to token storage file
            
        Returns:
            OAuthClient instance
        """
        config_path = Path(config_file).expanduser()
        
        if config_path.suffix in ['.yaml', '.yml']:
            try:
                import yaml
                with open(config_path, 'r') as f:
                    config = yaml.safe_load(f)
            except ImportError:
                raise ImportError("PyYAML required for YAML config files")
        elif config_path.suffix == '.json':
            with open(config_path, 'r') as f:
                config = json.load(f)
        else:
            raise ValueError(f"Unsupported config file format: {config_path.suffix}")
        
        oauth_config = config.get('oauth', {})
        
        # Check for client secret file first
        if 'client_secret_file' in oauth_config:
            return cls(
                client_secret_file=oauth_config['client_secret_file'],
                token_file=token_file or oauth_config.get('token_file')
            )
        
        # Otherwise use client_id and client_secret
        return cls(
            client_id=oauth_config.get('client_id'),
            client_secret=oauth_config.get('client_secret'),
            token_file=token_file or oauth_config.get('token_file')
        )
    
    @classmethod
    def from_client_secret_file(cls, client_secret_file: str, token_file: Optional[str] = None) -> 'OAuthClient':
        """
        Create OAuth client from Google client secret JSON file.
        
        Args:
            client_secret_file: Path to client_secret_*.json file from Google Cloud Console
            token_file: Path to token storage file
            
        Returns:
            OAuthClient instance
        """
        return cls(client_secret_file=client_secret_file, token_file=token_file)
    
    def _load_credentials(self) -> None:
        """Load credentials from token storage."""
        tokens = self.token_storage.load_tokens()
        if tokens:
            try:
                self.credentials = Credentials.from_authorized_user_info(tokens)
                if logger:
                    logger.debug("Credentials loaded from storage")
            except Exception as e:
                if logger:
                    logger.warning(f"Failed to load credentials: {e}")
                self.credentials = None
    
    def _save_credentials(self) -> None:
        """Save credentials to token storage."""
        if not self.credentials:
            return
        
        tokens = {
            'token': self.credentials.token,
            'refresh_token': self.credentials.refresh_token,
            'token_uri': self.credentials.token_uri,
            'client_id': self.credentials.client_id,
            'client_secret': self.credentials.client_secret,
            'scopes': self.credentials.scopes,
        }
        
        # Add expiry if available
        if self.credentials.expiry:
            tokens['expiry'] = self.credentials.expiry.isoformat()
        
        self.token_storage.save_tokens(tokens)
    
    def get_authorization_url(self, email: Optional[str] = None) -> str:
        """
        Generate OAuth authorization URL.
        
        Args:
            email: Optional email to pre-select account
            
        Returns:
            Authorization URL for user to visit
        """
        if self.client_secret_file:
            # Use InstalledAppFlow with client secret file
            flow = InstalledAppFlow.from_client_secrets_file(
                self.client_secret_file,
                self.SCOPES
            )
            flow.redirect_uri = 'urn:ietf:wg:oauth:2.0:oob'  # Out-of-band for desktop
            
            # Build authorization URL parameters
            auth_params = {
                'access_type': 'offline',
                'prompt': 'select_account consent'  # Force account selection and consent
            }
            
            # Add login_hint if email provided
            if email:
                auth_params['login_hint'] = email
            
            auth_url, _ = flow.authorization_url(**auth_params)
            return auth_url
        
        # Manual URL construction if we have client_id/secret
        params = {
            'client_id': self.client_id,
            'redirect_uri': 'urn:ietf:wg:oauth:2.0:oob',
            'scope': ' '.join(self.SCOPES),
            'response_type': 'code',
            'access_type': 'offline',
            'prompt': 'select_account consent'  # Force account selection
        }
        
        # Add login_hint if email provided
        if email:
            params['login_hint'] = email
        
        return f"https://accounts.google.com/o/oauth2/auth?{urlencode(params)}"
    
    def fetch_token(self, authorization_code: str) -> Dict:
        """
        Exchange authorization code for tokens.
        
        Args:
            authorization_code: Authorization code from OAuth flow
            
        Returns:
            Dictionary with token information
        """
        if self.client_secret_file:
            # Use InstalledAppFlow
            flow = InstalledAppFlow.from_client_secrets_file(
                self.client_secret_file,
                self.SCOPES
            )
            flow.redirect_uri = 'urn:ietf:wg:oauth:2.0:oob'
            
            try:
                flow.fetch_token(code=authorization_code)
                self.credentials = flow.credentials
                self._save_credentials()
                
                return {
                    'access_token': self.credentials.token,
                    'refresh_token': self.credentials.refresh_token,
                    'expires_in': 3600,  # Typical expiry
                }
            except Exception as e:
                if logger:
                    logger.error(f"Failed to fetch token: {e}")
                raise
        
        # Manual token exchange (if needed)
        raise NotImplementedError("Manual token exchange not implemented. Use client_secret_file.")
    
    def refresh_access_token(self) -> str:
        """
        Refresh access token using refresh token.
        
        Returns:
            New access token
            
        Raises:
            RefreshError: If refresh fails
        """
        if not self.credentials:
            raise ValueError("No credentials available. Please authenticate first.")
        
        if not self.credentials.refresh_token:
            raise ValueError("No refresh token available. Please re-authenticate.")
        
        try:
            # Refresh the token
            self.credentials.refresh(Request())
            self._save_credentials()
            
            if logger:
                logger.debug("Access token refreshed")
            
            return self.credentials.token
        except RefreshError as e:
            if logger:
                logger.error(f"Token refresh failed: {e}")
            # Clear invalid credentials
            self.credentials = None
            self.token_storage.delete_tokens()
            raise
    
    def get_valid_access_token(self) -> str:
        """
        Get a valid access token, refreshing if necessary.
        
        Returns:
            Valid access token
            
        Raises:
            ValueError: If not authenticated
        """
        if not self.credentials:
            raise ValueError("Not authenticated. Call authenticate() first.")
        
        # Check if token is expired or about to expire
        if not self.credentials.valid:
            if self.credentials.expired and self.credentials.refresh_token:
                self.refresh_access_token()
            else:
                raise ValueError("Token expired and no refresh token available. Please re-authenticate.")
        
        return self.credentials.token
    
    def is_authenticated(self) -> bool:
        """
        Check if client is authenticated.
        
        Returns:
            True if authenticated and token is valid or refreshable
        """
        if not self.credentials:
            return False
        
        # Check if we have a valid token or can refresh
        if self.credentials.valid:
            return True
        
        if self.credentials.expired and self.credentials.refresh_token:
            # Try to refresh
            try:
                self.refresh_access_token()
                return True
            except Exception:
                return False
        
        return False
    
    def authenticate(self, email: Optional[str] = None) -> None:
        """
        Perform interactive OAuth authentication flow.
        
        Args:
            email: Optional email to pre-select account
            
        This will:
        1. Generate authorization URL
        2. Open browser (if possible) or show URL
        3. Prompt user for authorization code
        4. Exchange code for tokens
        5. Save tokens
        """
        if self.client_secret_file:
            # Use InstalledAppFlow (simpler)
            flow = InstalledAppFlow.from_client_secrets_file(
                self.client_secret_file,
                self.SCOPES
            )
            
            # Run the flow with local server
            # This will automatically handle redirect_uri and open browser
            # We'll modify the browser opening to use incognito
            import webbrowser
            original_open = webbrowser.open
            
            def open_incognito(url):
                _open_browser_incognito(url)
                return True
            
            # Temporarily replace webbrowser.open
            webbrowser.open = open_incognito
            
            try:
                # Build authorization parameters
                # run_local_server passes these to authorization_url()
                auth_params = {
                    'access_type': 'offline',
                    'prompt': 'select_account consent'
                }
                if email:
                    auth_params['login_hint'] = email
                
                # Run the flow - it will handle redirect_uri automatically
                self.credentials = flow.run_local_server(
                    port=0,  # Use any available port
                    open_browser=True,  # Will use our incognito function
                    **auth_params
                )
            finally:
                # Restore original webbrowser.open
                webbrowser.open = original_open
            
            self._save_credentials()
            
            if logger:
                logger.info("OAuth authentication successful")
            
            return
        
        # Manual flow if we only have client_id/secret
        # Add login_hint to force specific account
        auth_url = self.get_authorization_url()
        
        print("\n" + "="*60)
        print("OAuth Authentication Required")
        print("="*60)
        print(f"\nPlease visit this URL to authorize the application:")
        print(f"\n{auth_url}\n")
        print("IMPORTANT: Make sure you select the correct Google account!")
        print("If you have multiple accounts, choose: tan@posigen.com\n")
        
        # Try to open browser
        try:
            import webbrowser
            webbrowser.open(auth_url)
            print("(Opened in your default browser)")
        except Exception:
            print("(Please copy and paste the URL into your browser)")
        
        print("\nAfter authorization, you'll be redirected to a page with an authorization code.")
        print("Copy the code and paste it below.\n")
        
        authorization_code = input("Enter authorization code: ").strip()
        
        if not authorization_code:
            raise ValueError("Authorization code is required")
        
        # Exchange code for tokens
        self.fetch_token(authorization_code)
        
        if logger:
            logger.info("OAuth authentication successful")

