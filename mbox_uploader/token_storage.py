"""
Token storage for OAuth 2.0 credentials.
"""

import json
import os
from pathlib import Path
from typing import Dict, Optional
from datetime import datetime

logger = None
try:
    import logging
    logger = logging.getLogger(__name__)
except ImportError:
    pass


class TokenStorage:
    """Manages OAuth 2.0 token storage."""
    
    def __init__(self, token_file: Optional[str] = None):
        """
        Initialize token storage.
        
        Args:
            token_file: Path to token file. Defaults to ~/.mbox_uploader/tokens.json
        """
        if token_file is None:
            token_file = str(Path.home() / '.mbox_uploader' / 'tokens.json')
        
        self.token_file = Path(token_file).expanduser()
        self.token_file.parent.mkdir(parents=True, exist_ok=True)
    
    def save_tokens(self, tokens: Dict) -> None:
        """
        Save tokens to file.
        
        Args:
            tokens: Dictionary containing token data
        """
        try:
            # Ensure directory exists
            self.token_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Set secure file permissions (owner read/write only)
            with open(self.token_file, 'w') as f:
                json.dump(tokens, f, indent=2)
            
            # Set file permissions to 600 (owner read/write only)
            os.chmod(self.token_file, 0o600)
            
            if logger:
                logger.debug(f"Tokens saved to {self.token_file}")
        except Exception as e:
            if logger:
                logger.error(f"Failed to save tokens: {e}")
            raise
    
    def load_tokens(self) -> Optional[Dict]:
        """
        Load tokens from file.
        
        Returns:
            Dictionary with token data, or None if file doesn't exist
        """
        if not self.token_file.exists():
            return None
        
        try:
            with open(self.token_file, 'r') as f:
                tokens = json.load(f)
            
            if logger:
                logger.debug(f"Tokens loaded from {self.token_file}")
            
            return tokens
        except json.JSONDecodeError as e:
            if logger:
                logger.warning(f"Invalid token file format: {e}")
            return None
        except Exception as e:
            if logger:
                logger.error(f"Failed to load tokens: {e}")
            return None
    
    def delete_tokens(self) -> None:
        """Delete token file."""
        try:
            if self.token_file.exists():
                self.token_file.unlink()
                if logger:
                    logger.info(f"Tokens deleted from {self.token_file}")
        except Exception as e:
            if logger:
                logger.error(f"Failed to delete tokens: {e}")
    
    def token_expired(self, tokens: Optional[Dict] = None) -> bool:
        """
        Check if access token is expired.
        
        Args:
            tokens: Token dictionary. If None, loads from file.
            
        Returns:
            True if token is expired or missing, False otherwise
        """
        if tokens is None:
            tokens = self.load_tokens()
        
        if not tokens:
            return True
        
        expiry_str = tokens.get('expiry')
        if not expiry_str:
            return True
        
        try:
            from datetime import datetime, timezone
            # Parse ISO format timestamp
            if expiry_str.endswith('Z'):
                expiry = datetime.fromisoformat(expiry_str.replace('Z', '+00:00'))
            else:
                expiry = datetime.fromisoformat(expiry_str)
            
            # Add 5-minute buffer (refresh 5 min before expiry)
            buffer_seconds = 300
            now = datetime.now(timezone.utc)
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            
            return (expiry.timestamp() - buffer_seconds) <= now.timestamp()
        except Exception as e:
            if logger:
                logger.warning(f"Failed to parse token expiry: {e}")
            return True

