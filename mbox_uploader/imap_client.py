"""
IMAP client module for uploading emails to Gmail.
"""

import imaplib
import ssl
import socket
import re
import logging
from typing import Optional, List, Tuple, Callable
from email.message import EmailMessage
from datetime import datetime

from . import (
    ImapConnectionError,
    ImapAuthenticationError,
    ImapUploadError,
)
from .utils import retry_with_backoff

logger = logging.getLogger(__name__)


class ImapUploader:
    """IMAP client for uploading emails to Gmail."""
    
    def __init__(
        self,
        email: str,
        password: Optional[str] = None,
        oauth_token: Optional[str] = None,
        oauth_token_refresh_callback: Optional[Callable[[], str]] = None,
        host: str = 'imap.gmail.com',
        port: int = 993
    ):
        """
        Initialize IMAP uploader.
        
        Args:
            email: Gmail email address
            password: Gmail app password (for traditional auth)
            oauth_token: OAuth 2.0 access token (for OAuth auth)
            oauth_token_refresh_callback: Optional callback to refresh OAuth token
                                          Should return a new access token string
            host: IMAP server hostname (default: imap.gmail.com)
            port: IMAP server port (default: 993)
            
        Raises:
            ValueError: If neither password nor oauth_token is provided
        """
        if not password and not oauth_token:
            raise ValueError("Either password or oauth_token must be provided")
        
        self.email = email
        self.password = password
        self.oauth_token = oauth_token
        self.oauth_token_refresh_callback = oauth_token_refresh_callback
        self.host = host
        self.port = port
        self.imap: Optional[imaplib.IMAP4_SSL] = None
        self._connected = False
        self._timeout = 30
        # Gmail message size limit (25MB, but use 24MB for safety margin)
        self._max_message_size = 24 * 1024 * 1024  # 24MB in bytes
    
    @retry_with_backoff(
        max_retries=3,
        base_delay=2.0,
        exceptions=(ImapConnectionError, socket.timeout, socket.error)
    )
    def connect(self) -> None:
        """
        Establish SSL connection to IMAP server and authenticate.
        Includes retry logic with exponential backoff.
        
        Raises:
            ImapConnectionError: If connection fails
            ImapAuthenticationError: If authentication fails
        """
        if self._connected and self.imap:
            # Verify connection is still alive
            if self.is_connected():
                logger.debug("Already connected to IMAP server")
                return
            else:
                logger.warning("Connection lost, reconnecting...")
                self._connected = False
        
        # Refresh OAuth token before connecting if we have a callback
        if self.oauth_token and self.oauth_token_refresh_callback:
            try:
                logger.debug("Refreshing OAuth token before connection...")
                new_token = self.oauth_token_refresh_callback()
                if new_token:
                    self.oauth_token = new_token
                    logger.debug("OAuth token refreshed successfully")
            except Exception as e:
                logger.warning(f"Failed to refresh OAuth token: {e}")
                # Continue with existing token, might still work
        
        try:
            context = ssl.create_default_context()
            self.imap = imaplib.IMAP4_SSL(
                self.host,
                self.port,
                ssl_context=context
            )
            # Set socket timeout
            if self.imap.socket():
                self.imap.socket().settimeout(self._timeout)
            
            # Authenticate using OAuth or password
            if self.oauth_token:
                self._authenticate_xoauth2(self.email, self.oauth_token)
            else:
                # Traditional password authentication
                typ, data = self.imap.login(self.email, self.password)
                if typ != 'OK':
                    error_msg = str(data[0]) if isinstance(data, tuple) and data else str(data)
                    raise ImapAuthenticationError(
                        f"Login failed: {error_msg}. "
                        "Please verify your email and app password are correct. "
                        "Make sure you're using a Gmail App Password, not your regular password."
                    )
            
            self._connected = True
            logger.info(f"Successfully connected to {self.host}:{self.port}")
        except socket.timeout as e:
            raise ImapConnectionError(
                f"Connection timeout to {self.host}:{self.port}. "
                "Check your network connection."
            ) from e
        except socket.gaierror as e:
            raise ImapConnectionError(
                f"DNS resolution failed for {self.host}. "
                "Check your internet connection and hostname."
            ) from e
        except socket.error as e:
            raise ImapConnectionError(
                f"Failed to connect to IMAP server {self.host}:{self.port}: {e}. "
                "Check your network connection and firewall settings."
            ) from e
        except imaplib.IMAP4.error as e:
            error_str = str(e)
            if 'AUTHENTICATE' in error_str or 'LOGIN' in error_str:
                raise ImapAuthenticationError(
                    f"Authentication failed: {error_str}. "
                    "Please verify:\n"
                    "1. Your email address is correct\n"
                    "2. You're using a Gmail App Password (not your regular password)\n"
                    "3. 2-Step Verification is enabled on your Google account\n"
                    "4. App Password is generated correctly"
                ) from e
            else:
                raise ImapAuthenticationError(f"IMAP error: {error_str}") from e
        except Exception as e:
            raise ImapConnectionError(f"Unexpected connection error: {e}") from e
    
    def disconnect(self) -> None:
        """Close IMAP connection and logout."""
        if self.imap:
            try:
                # Try to close any selected folder first
                try:
                    self.imap.close()
                except (imaplib.IMAP4.error, AttributeError):
                    pass
            except Exception:
                pass
            try:
                self.imap.logout()
            except Exception:
                pass
            self.imap = None
            self._connected = False
    
    def is_connected(self) -> bool:
        """
        Check if currently connected to IMAP server.
        
        Returns:
            bool: True if connected, False otherwise
        """
        if not self._connected or not self.imap:
            return False
        
        # Try a NOOP command to verify connection is still alive
        try:
            typ, _ = self.imap.noop()
            return typ == 'OK'
        except Exception:
            return False
    
    def _authenticate_xoauth2(self, email: str, access_token: str) -> None:
        """
        Authenticate using IMAP XOAUTH2 mechanism.
        
        Args:
            email: Email address
            access_token: OAuth 2.0 access token
            
        Raises:
            ImapAuthenticationError: If authentication fails
        """
        try:
            # Validate token is not empty
            if not access_token or not access_token.strip():
                raise ImapAuthenticationError(
                    "OAuth access token is empty. Please re-authenticate."
                )
            
            # Build XOAUTH2 authentication string
            # Format: user=EMAIL\x01auth=Bearer TOKEN\x01\x01
            # Note: \x01 is ASCII SOH (Start of Header) character
            auth_string = f"user={email}\x01auth=Bearer {access_token}\x01\x01"
            
            # Encode to bytes (but NOT base64 - imaplib handles that internally)
            auth_bytes = auth_string.encode('utf-8')
            
            # Authenticate using XOAUTH2
            # The authenticate method expects a callable that returns the auth string
            # imaplib will base64-encode it automatically
            def auth_func(x):
                return auth_bytes
            
            typ, data = self.imap.authenticate('XOAUTH2', auth_func)
            
            if typ != 'OK':
                error_msg = str(data[0]) if isinstance(data, tuple) and data else str(data)
                error_str = error_msg.lower()
                
                if 'invalid' in error_str or 'expired' in error_str or '401' in error_str:
                    raise ImapAuthenticationError(
                        f"OAuth token invalid or expired: {error_msg}. "
                        "Please re-authenticate using OAuth."
                    )
                else:
                    raise ImapAuthenticationError(
                        f"XOAUTH2 authentication failed: {error_msg}"
                    )
            
            logger.debug("XOAUTH2 authentication successful")
            
        except imaplib.IMAP4.error as e:
            error_str = str(e).lower()
            if 'invalid' in error_str or 'expired' in error_str or '401' in error_str:
                raise ImapAuthenticationError(
                    f"OAuth token invalid or expired: {e}. "
                    "Please re-authenticate using OAuth."
                ) from e
            raise ImapAuthenticationError(f"XOAUTH2 authentication error: {e}") from e
        except Exception as e:
            raise ImapAuthenticationError(f"Unexpected XOAUTH2 error: {e}") from e
    
    def reconnect(self) -> None:
        """
        Reconnect to IMAP server if connection is lost.
        Includes retry logic and OAuth token refresh if needed.
        
        Raises:
            ImapConnectionError: If reconnection fails
            ImapAuthenticationError: If re-authentication fails
        """
        logger.info("Reconnecting to IMAP server...")
        
        # Refresh OAuth token if we have a callback and are using OAuth
        if self.oauth_token and self.oauth_token_refresh_callback:
            try:
                logger.debug("Refreshing OAuth token before reconnection...")
                new_token = self.oauth_token_refresh_callback()
                if new_token:
                    self.oauth_token = new_token
                    logger.debug("OAuth token refreshed successfully")
            except Exception as e:
                logger.warning(f"Failed to refresh OAuth token: {e}")
                # Continue with existing token, might still work
        
        self.disconnect()
        self.connect()
    
    def validate_connection(self) -> bool:
        """
        Validate IMAP connection before starting upload.
        Reconnects if connection is lost.
        
        Returns:
            bool: True if connection is valid
        """
        if not self.is_connected():
            logger.warning("Connection lost, attempting to reconnect...")
            try:
                self.reconnect()
                return True
            except Exception as e:
                logger.error(f"Failed to reconnect: {e}")
                return False
        return True
    
    def list_folders(self) -> List[str]:
        """
        List all available folders/labels on the IMAP server.
        
        Returns:
            List[str]: List of folder names
            
        Raises:
            ImapConnectionError: If not connected
            ImapUploadError: If listing fails
        """
        if not self.is_connected():
            raise ImapConnectionError("Not connected to IMAP server. Call connect() first.")
        
        try:
            typ, data = self.imap.list()
            if typ != 'OK':
                raise ImapUploadError(f"Failed to list folders: {data}")
            
            folders = []
            for folder_info in data:
                # Parse folder name from IMAP LIST response
                # Format: '(\\HasNoChildren) "/" "INBOX"'
                folder_str = folder_info.decode('utf-8')
                # Extract folder name (usually in quotes at the end)
                match = re.search(r'"([^"]+)"$', folder_str)
                if match:
                    folders.append(match.group(1))
            
            return folders
        except imaplib.IMAP4.error as e:
            raise ImapUploadError(f"IMAP error while listing folders: {e}") from e
        except Exception as e:
            raise ImapUploadError(f"Unexpected error while listing folders: {e}") from e
    
    def create_folder(self, folder_name: str) -> bool:
        """
        Create a folder/label if it doesn't exist.
        
        Args:
            folder_name: Name of folder to create
            
        Returns:
            bool: True if folder created or already exists
            
        Raises:
            ImapConnectionError: If not connected
            ImapUploadError: If creation fails
        """
        if not self.is_connected():
            raise ImapConnectionError("Not connected to IMAP server. Call connect() first.")
        
        # Sanitize folder name
        sanitized_name = self._sanitize_folder_name(folder_name)
        
        try:
            typ, data = self.imap.create(sanitized_name)
            if typ == 'OK':
                return True
            # Folder might already exist
            if 'already exists' in str(data).lower() or 'ALREADYEXISTS' in str(data):
                return True
            raise ImapUploadError(f"Failed to create folder: {data}")
        except imaplib.IMAP4.error as e:
            error_str = str(e)
            if 'already exists' in error_str.lower() or 'ALREADYEXISTS' in error_str:
                return True
            raise ImapUploadError(f"IMAP error while creating folder: {e}") from e
        except Exception as e:
            raise ImapUploadError(f"Unexpected error while creating folder: {e}") from e
    
    def _sanitize_folder_name(self, folder_name: str) -> str:
        """
        Sanitize folder name to comply with Gmail label restrictions.
        
        Gmail labels:
        - Cannot contain certain special characters
        - Spaces are allowed
        - Case-sensitive
        
        Args:
            folder_name: Original folder name
            
        Returns:
            str: Sanitized folder name
        """
        # Remove or replace problematic characters
        # Gmail labels can contain: letters, numbers, spaces, hyphens, underscores
        # Remove: / \ : * ? " < > |
        sanitized = re.sub(r'[\/\\:*?"<>|]', '_', folder_name)
        
        # Remove leading/trailing spaces and dots
        sanitized = sanitized.strip(' .')
        
        # Replace multiple spaces with single space
        sanitized = re.sub(r'\s+', ' ', sanitized)
        
        # Ensure it's not empty
        if not sanitized:
            sanitized = 'Imported'
        
        return sanitized
    
    def ensure_folder_exists(self, folder_name: str) -> str:
        """
        Ensure folder exists, creating it if necessary.
        Returns the sanitized folder name.
        
        Args:
            folder_name: Desired folder name
            
        Returns:
            str: Sanitized folder name that exists on server
        """
        sanitized = self._sanitize_folder_name(folder_name)
        
        # Check if folder exists
        try:
            folders = self.list_folders()
            if sanitized in folders:
                return sanitized
        except Exception:
            # If listing fails, try to create anyway
            pass
        
        # Create folder if it doesn't exist
        self.create_folder(sanitized)
        return sanitized
    
    def get_message_size(self, message: EmailMessage) -> int:
        """
        Get the size of a message in bytes.
        
        Args:
            message: EmailMessage to measure
            
        Returns:
            int: Size in bytes
        """
        return len(message.as_bytes())
    
    def can_upload_message(self, message: EmailMessage) -> Tuple[bool, Optional[str]]:
        """
        Check if a message can be uploaded (size check).
        
        Args:
            message: EmailMessage to check
            
        Returns:
            Tuple[bool, Optional[str]]: (can_upload, error_message)
                - can_upload: True if message can be uploaded
                - error_message: Error description if cannot upload, None otherwise
        """
        message_size = self.get_message_size(message)
        if message_size > self._max_message_size:
            size_mb = message_size / (1024 * 1024)
            max_mb = self._max_message_size / (1024 * 1024)
            error_msg = (
                f"Message too large: {size_mb:.2f}MB exceeds limit of {max_mb}MB. "
                "Gmail has a 25MB message size limit."
            )
            return False, error_msg
        return True, None
    
    def _serialize_message(self, message: EmailMessage) -> bytes:
        """
        Serialize email message to RFC 2822 format bytes.
        Handles encoding issues gracefully.
        
        Args:
            message: EmailMessage to serialize
            
        Returns:
            bytes: Message in RFC 2822 format
        """
        try:
            # Use as_bytes() which returns proper RFC 2822 format
            message_bytes = message.as_bytes()
            return message_bytes
        except Exception as e:
            raise ImapUploadError(f"Failed to serialize message: {e}") from e
    
    def upload_message(
        self,
        message: EmailMessage,
        folder: str = 'INBOX',
        flags: str = '()'
    ) -> bool:
        """
        Upload an email message to the specified folder.
        Includes retry logic with automatic reconnection.
        
        Args:
            message: EmailMessage object to upload
            folder: Target folder/label name (default: 'INBOX')
            flags: IMAP flags for the message (default: '()' for no flags)
                   Use '(\Seen)' for read, '(\Seen \Flagged)' for read and flagged
            
        Returns:
            bool: True if upload successful
            
        Raises:
            ImapUploadError: If upload fails or message is too large
            ImapConnectionError: If not connected
        """
        # Validate and reconnect if needed
        if not self.validate_connection():
            raise ImapConnectionError("Not connected to IMAP server and reconnection failed.")
        
        # Check message size before upload
        message_size = self.get_message_size(message)
        if message_size > self._max_message_size:
            size_mb = message_size / (1024 * 1024)
            max_mb = self._max_message_size / (1024 * 1024)
            raise ImapUploadError(
                f"Message too large: {size_mb:.2f}MB exceeds limit of {max_mb}MB. "
                "Gmail has a 25MB message size limit. "
                "Consider removing large attachments or splitting the message."
            )
        
        # Call internal method with retry logic
        try:
            return self._upload_message_internal(message, folder, flags, message_size)
        except (socket.error, imaplib.IMAP4.abort) as e:
            # Connection lost, mark as disconnected
            self._connected = False
            logger.error(f"Connection lost during upload: {e}")
            # Try to reconnect and retry once
            try:
                logger.info("Attempting to reconnect...")
                self.reconnect()
                # Retry the upload once after reconnection
                logger.info("Retrying upload after reconnection...")
                return self._upload_message_internal(message, folder, flags, message_size)
            except Exception as retry_error:
                raise ImapConnectionError(
                    f"Connection lost during upload and reconnection failed: {retry_error}"
                ) from retry_error
        except imaplib.IMAP4.error as e:
            error_str = str(e).lower()
            if 'too large' in error_str or 'size' in error_str:
                # Don't retry size errors
                raise ImapUploadError(
                    f"Message too large for IMAP server: {e}. "
                    f"Message size: {message_size / (1024 * 1024):.2f}MB"
                ) from e
            # Retry on other IMAP errors
            logger.warning(f"IMAP error during upload: {e}, will retry")
            raise ImapUploadError(f"IMAP error during upload: {e}") from e
        except ImapUploadError:
            # Re-raise our custom errors (don't retry)
            raise
        except Exception as e:
            logger.error(f"Unexpected error during upload: {e}")
            raise ImapUploadError(f"Unexpected error during upload: {e}") from e
    
    def _upload_message_internal(
        self,
        message: EmailMessage,
        folder: str,
        flags: str,
        message_size: int
    ) -> bool:
        """
        Internal method for uploading message (used for retries).
        
        Args:
            message: EmailMessage object to upload
            folder: Target folder/label name
            flags: IMAP flags
            message_size: Pre-calculated message size
            
        Returns:
            bool: True if upload successful
        """
        # Ensure folder exists
        folder = self.ensure_folder_exists(folder)
        
        # Serialize message to RFC 2822 format
        message_bytes = self._serialize_message(message)
        
        # Format date for IMAP APPEND
        # IMAP APPEND expects datetime object or None
        date_dt = self._format_imap_date(message.get('Date'))
        
        # Upload message using IMAP APPEND
        typ, data = self.imap.append(
            folder,
            flags,
            date_dt,  # Pass datetime object directly (or None)
            message_bytes
        )
        
        if typ != 'OK':
            error_msg = str(data[0]) if isinstance(data, tuple) and data else str(data)
            
            # Check for specific error conditions
            error_str = str(error_msg).lower()
            if 'too large' in error_str or 'size' in error_str:
                # Don't retry size errors
                raise ImapUploadError(
                    f"Message rejected: {error_msg}. "
                    f"Message size: {message_size / (1024 * 1024):.2f}MB. "
                    "Gmail has a 25MB message size limit."
                )
            elif 'quota' in error_str or 'storage' in error_str:
                # Don't retry quota errors
                raise ImapUploadError(
                    f"Storage quota exceeded: {error_msg}. "
                    "Please free up space in your Gmail account."
                )
            else:
                # Retry on other errors
                raise ImapUploadError(f"APPEND failed: {error_msg}")
        
        logger.debug(f"Successfully uploaded message to {folder}")
        return True
    
    def _format_imap_date(self, date_header: Optional[str]) -> Optional[datetime]:
        """
        Format date header for IMAP APPEND command.
        Preserves original email date with timezone information.
        
        IMAP APPEND expects a datetime object or None.
        Format: datetime object with timezone
        
        Args:
            date_header: Date header value from email message
            
        Returns:
            Optional[datetime]: Datetime object for IMAP APPEND, or None to use server date
        """
        if not date_header:
            # Return None to let IMAP server use current date
            return None
        
        try:
            from email.utils import parsedate_to_datetime
            dt = parsedate_to_datetime(date_header)
            
            # Ensure we have a datetime object
            if not isinstance(dt, datetime):
                # If parsedate_to_datetime returns something else, try dateutil
                raise ValueError("parsedate_to_datetime returned non-datetime object")
            
            # Ensure timezone is included
            if dt.tzinfo is None:
                # If no timezone, assume UTC
                from datetime import timezone
                dt = dt.replace(tzinfo=timezone.utc)
            
            return dt
        except (ValueError, TypeError, AttributeError) as e:
            # Try with dateutil if available
            try:
                from dateutil import parser as date_parser
                dt = date_parser.parse(date_header)
                if not isinstance(dt, datetime):
                    # If dateutil returns something unexpected, use None
                    logger.warning(f"Date parser returned unexpected type: {type(dt)}")
                    return None
                if dt.tzinfo is None:
                    from datetime import timezone
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            except Exception as parse_error:
                # If all parsing fails, log and return None to use server date
                logger.debug(f"Failed to parse date '{date_header}': {parse_error}")
                return None
    
    def update_oauth_token(self, new_token: str) -> None:
        """
        Update OAuth token and re-authenticate if connected.
        
        Args:
            new_token: New OAuth access token
        """
        self.oauth_token = new_token
        if self._connected and self.imap:
            # Re-authenticate with new token
            try:
                self.disconnect()
                self.connect()
            except Exception as e:
                logger.warning(f"Failed to re-authenticate with new token: {e}")
    
    def validate_credentials(self) -> Tuple[bool, str]:
        """
        Validate credentials by attempting to connect and authenticate.
        
        Returns:
            Tuple[bool, str]: (is_valid, error_message)
                - is_valid: True if credentials are valid
                - error_message: Error description if invalid, empty string if valid
        """
        try:
            # Try to connect and authenticate
            if not self._connected:
                self.connect()
            else:
                # Verify connection is still valid
                if not self.is_connected():
                    self.connect()
            
            # If we get here, credentials are valid
            return True, ""
        except ImapAuthenticationError as e:
            return False, f"Authentication failed: {e}"
        except ImapConnectionError as e:
            return False, f"Connection failed: {e}"
        except Exception as e:
            return False, f"Unexpected error: {e}"
    
    def preflight_check(self) -> Tuple[bool, List[str]]:
        """
        Perform pre-flight checks before starting upload.
        
        Returns:
            Tuple[bool, List[str]]: (all_checks_passed, list_of_errors)
        """
        errors = []
        
        # Check connection
        if not self.validate_connection():
            errors.append("IMAP connection is not available")
        
        # Check credentials
        is_valid, error_msg = self.validate_credentials()
        if not is_valid:
            errors.append(f"Credential validation failed: {error_msg}")
        
        return len(errors) == 0, errors
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()

