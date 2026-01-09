"""
Mbox Uploader - A tool for uploading mbox email archive files directly to Gmail.
"""

__version__ = "0.1.0"

# Custom exception hierarchy
class MboxUploaderError(Exception):
    """
    Base exception for all mbox uploader errors.
    
    All custom exceptions inherit from this class.
    """
    def __init__(self, message: str, suggestion: str = None):
        """
        Initialize error with message and optional suggestion.
        
        Args:
            message: Error message
            suggestion: Optional actionable suggestion for resolving the error
        """
        super().__init__(message)
        self.message = message
        self.suggestion = suggestion
    
    def __str__(self) -> str:
        """Return formatted error message with suggestion if available."""
        if self.suggestion:
            return f"{self.message}\n\nSuggestion: {self.suggestion}"
        return self.message


class MboxParseError(MboxUploaderError):
    """
    Raised when MBOX file parsing fails.
    
    Common causes:
    - Invalid MBOX format
    - Encoding issues
    - Corrupted file
    """
    pass


class ImapConnectionError(MboxUploaderError):
    """
    Raised when IMAP connection fails.
    
    Common causes:
    - Network connectivity issues
    - Firewall blocking IMAP port
    - Incorrect host/port
    - DNS resolution failure
    """
    pass


class ImapAuthenticationError(MboxUploaderError):
    """
    Raised when IMAP authentication fails.
    
    Common causes:
    - Incorrect email or password
    - Using regular password instead of App Password
    - 2-Step Verification not enabled
    - Account locked or suspended
    """
    pass


class ImapUploadError(MboxUploaderError):
    """
    Raised when email upload via IMAP fails.
    
    Common causes:
    - Message too large (exceeds Gmail's 25MB limit)
    - Storage quota exceeded
    - Invalid message format
    - IMAP server error
    """
    pass

