"""
Security utilities for handling sensitive data.
"""

import re
import logging
from typing import Any

logger = logging.getLogger(__name__)


class SensitiveDataFilter(logging.Filter):
    """Filter to redact sensitive data from log messages."""
    
    SENSITIVE_PATTERNS = [
        (r'password["\']?\s*[:=]\s*["\']?([^"\'\s]+)', r'password="***"'),
        (r'--password\s+([^\s]+)', r'--password ***'),
        (r'GMAIL_PASSWORD["\']?\s*[:=]\s*["\']?([^"\'\s]+)', r'GMAIL_PASSWORD="***"'),
        (r'app.?password["\']?\s*[:=]\s*["\']?([^"\'\s]+)', r'app_password="***"'),
    ]
    
    def filter(self, record: logging.LogRecord) -> bool:
        """Filter log record to redact sensitive data."""
        if hasattr(record, 'msg') and record.msg:
            msg = str(record.msg)
            for pattern, replacement in self.SENSITIVE_PATTERNS:
                msg = re.sub(pattern, replacement, msg, flags=re.IGNORECASE)
            record.msg = msg
        
        if hasattr(record, 'args') and record.args:
            args = list(record.args)
            for i, arg in enumerate(args):
                if isinstance(arg, str):
                    for pattern, replacement in self.SENSITIVE_PATTERNS:
                        args[i] = re.sub(pattern, replacement, arg, flags=re.IGNORECASE)
            record.args = tuple(args)
        
        return True


def sanitize_path(path: str) -> str:
    """
    Sanitize file path to prevent path traversal attacks.
    
    Args:
        path: File path to sanitize
        
    Returns:
        Sanitized path
        
    Raises:
        ValueError: If path contains dangerous patterns
    """
    # Resolve to absolute path to prevent traversal
    from pathlib import Path
    try:
        resolved = Path(path).resolve()
        # Check for dangerous patterns
        if '..' in str(resolved):
            raise ValueError(f"Path contains traversal pattern: {path}")
        return str(resolved)
    except (ValueError, OSError) as e:
        raise ValueError(f"Invalid path: {path}") from e


def redact_sensitive_data(data: Any) -> str:
    """
    Redact sensitive data from string representation.
    
    Args:
        data: Data to redact
        
    Returns:
        String with sensitive data redacted
    """
    if not isinstance(data, str):
        data = str(data)
    
    # Redact passwords
    for pattern, replacement in SensitiveDataFilter.SENSITIVE_PATTERNS:
        data = re.sub(pattern, replacement, data, flags=re.IGNORECASE)
    
    return data

