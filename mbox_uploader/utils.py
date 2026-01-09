"""
Utility functions and helpers.
"""

import time
import logging
import shutil
from functools import wraps
from typing import Callable, Type, Tuple, Any
from pathlib import Path

from . import (
    ImapConnectionError,
    ImapUploadError,
)
from .security import SensitiveDataFilter


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exceptions: Tuple[Type[Exception], ...] = (ImapConnectionError,)
):
    """
    Decorator for retrying functions with exponential backoff.
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Base delay in seconds for exponential backoff
        max_delay: Maximum delay in seconds (caps the exponential growth)
        exceptions: Tuple of exception types to catch and retry on
        
    Returns:
        Decorated function with retry logic
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt == max_retries - 1:
                        # Last attempt failed, raise the exception
                        raise
                    
                    # Calculate delay with exponential backoff
                    delay = min(base_delay * (2 ** attempt), max_delay)
                    
                    # Log retry attempt
                    logger = logging.getLogger(__name__)
                    logger.warning(
                        f"Retry attempt {attempt + 1}/{max_retries} for {func.__name__} "
                        f"after {delay:.2f}s delay. Error: {e}"
                    )
                    
                    time.sleep(delay)
            
            # Should never reach here, but just in case
            if last_exception:
                raise last_exception
            raise RuntimeError("Retry logic failed unexpectedly")
        
        return wrapper
    return decorator


def validate_mbox_file(mbox_path: str) -> Tuple[bool, str]:
    """
    Validate that MBOX file exists and is readable.
    
    Args:
        mbox_path: Path to MBOX file
        
    Returns:
        Tuple[bool, str]: (is_valid, error_message)
            - is_valid: True if file is valid, False otherwise
            - error_message: Error description if invalid, empty string if valid
    """
    import os
    path = Path(mbox_path)
    
    if not path.exists():
        return False, f"MBOX file not found: {mbox_path}"
    
    if not path.is_file():
        return False, f"Path is not a file: {mbox_path}"
    
    # Check if file is readable using os.access
    if not os.access(path, os.R_OK):
        return False, f"MBOX file is not readable: {mbox_path}"
    
    # Check file size (should be > 0)
    if path.stat().st_size == 0:
        return False, f"MBOX file is empty: {mbox_path}"
    
    return True, ""


def check_disk_space(path: str, required_bytes: int = 1024 * 1024) -> Tuple[bool, str]:
    """
    Check if there's enough disk space available.
    
    Args:
        path: Path to check disk space for
        required_bytes: Required bytes (default: 1MB for checkpoint files)
        
    Returns:
        Tuple[bool, str]: (has_space, error_message)
            - has_space: True if enough space available
            - error_message: Error description if no space, empty string if OK
    """
    try:
        path_obj = Path(path)
        # Get parent directory for disk space check
        check_path = path_obj.parent if path_obj.is_file() else path_obj
        
        # Get disk usage
        total, used, free = shutil.disk_usage(check_path)
        
        if free < required_bytes:
            free_mb = free / (1024 * 1024)
            required_mb = required_bytes / (1024 * 1024)
            return False, (
                f"Insufficient disk space: {free_mb:.2f}MB free, "
                f"{required_mb:.2f}MB required"
            )
        
        return True, ""
    except Exception as e:
        # If we can't check, assume it's OK (don't block)
        return True, f"Could not check disk space: {e}"


def estimate_upload_time(
    message_count: int,
    avg_message_size_kb: float = 50.0,
    upload_rate_kbps: float = 100.0
) -> Tuple[float, str]:
    """
    Estimate upload time based on message count and average size.
    
    Args:
        message_count: Number of messages to upload
        avg_message_size_kb: Average message size in KB (default: 50KB)
        upload_rate_kbps: Upload rate in KB/s (default: 100KB/s)
        
    Returns:
        Tuple[float, str]: (seconds, formatted_time_string)
    """
    if message_count == 0:
        return 0.0, "0 seconds"
    
    total_size_mb = (message_count * avg_message_size_kb) / 1024
    total_seconds = (message_count * avg_message_size_kb) / upload_rate_kbps
    
    # Format time string
    if total_seconds < 60:
        time_str = f"{int(total_seconds)} seconds"
    elif total_seconds < 3600:
        minutes = int(total_seconds / 60)
        seconds = int(total_seconds % 60)
        time_str = f"{minutes}m {seconds}s"
    else:
        hours = int(total_seconds / 3600)
        minutes = int((total_seconds % 3600) / 60)
        time_str = f"{hours}h {minutes}m"
    
    return total_seconds, f"{time_str} (~{total_size_mb:.1f}MB)"


def setup_logging(
    log_file: str = None,
    log_level: int = logging.INFO,
    verbose: bool = False,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5
) -> logging.Logger:
    """
    Set up structured logging for the application.
    
    Args:
        log_file: Path to log file (optional)
        log_level: Logging level (default: INFO)
        verbose: If True, set level to DEBUG
        
    Returns:
        logging.Logger: Configured logger instance
    """
    if verbose:
        log_level = logging.DEBUG
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Get root logger
    logger = logging.getLogger('mbox_uploader')
    logger.setLevel(log_level)
    
    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Add sensitive data filter
    sensitive_filter = SensitiveDataFilter()
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(sensitive_filter)
    logger.addHandler(console_handler)
    
    # File handler with rotation (if specified)
    if log_file:
        from logging.handlers import RotatingFileHandler
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        file_handler.addFilter(sensitive_filter)
        logger.addHandler(file_handler)
    
    return logger
