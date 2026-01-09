"""
Validation and pre-flight checks for upload operations.
"""

import logging
from typing import List, Tuple
from pathlib import Path

from .utils import validate_mbox_file, check_disk_space, estimate_upload_time
from .imap_client import ImapUploader
from .mbox_parser import MboxParser

logger = logging.getLogger(__name__)


def validate_upload_operation(
    mbox_paths: List[str],
    uploader: ImapUploader,
    checkpoint_path: str = None
) -> Tuple[bool, List[str]]:
    """
    Perform comprehensive validation before starting upload operation.
    
    Args:
        mbox_paths: List of MBOX file paths to validate
        uploader: ImapUploader instance to validate
        checkpoint_path: Optional checkpoint file path for disk space check
        
    Returns:
        Tuple[bool, List[str]]: (all_valid, list_of_errors)
            - all_valid: True if all validations passed
            - list_of_errors: List of error messages if any validation failed
    """
    errors = []
    
    # Validate MBOX files
    logger.info("Validating MBOX files...")
    for mbox_path in mbox_paths:
        is_valid, error_msg = validate_mbox_file(mbox_path)
        if not is_valid:
            errors.append(f"MBOX validation failed for {mbox_path}: {error_msg}")
        else:
            # Try to parse and count messages
            try:
                parser = MboxParser(mbox_path)
                count = parser.get_message_count()
                logger.info(f"  ✓ {mbox_path}: {count} messages")
            except Exception as e:
                errors.append(f"Failed to parse {mbox_path}: {e}")
    
    # Validate IMAP connection and credentials
    logger.info("Validating IMAP connection and credentials...")
    is_valid, imap_errors = uploader.preflight_check()
    if not is_valid:
        errors.extend(imap_errors)
    else:
        logger.info("  ✓ IMAP connection and credentials valid")
    
    # Check disk space for checkpoint file
    if checkpoint_path:
        logger.info(f"Checking disk space for checkpoint file: {checkpoint_path}")
        has_space, space_error = check_disk_space(checkpoint_path, required_bytes=10 * 1024 * 1024)  # 10MB
        if not has_space:
            errors.append(f"Disk space check failed: {space_error}")
        else:
            logger.info("  ✓ Sufficient disk space available")
    
    # Estimate upload time
    try:
        total_messages = 0
        for mbox_path in mbox_paths:
            try:
                parser = MboxParser(mbox_path)
                total_messages += parser.get_message_count()
            except Exception:
                pass
        
        if total_messages > 0:
            _, time_str = estimate_upload_time(total_messages)
            logger.info(f"Estimated upload time: {time_str} for {total_messages} messages")
    except Exception as e:
        logger.warning(f"Could not estimate upload time: {e}")
    
    if errors:
        logger.error(f"Validation failed with {len(errors)} error(s):")
        for error in errors:
            logger.error(f"  ✗ {error}")
    else:
        logger.info("All pre-flight checks passed ✓")
    
    return len(errors) == 0, errors

