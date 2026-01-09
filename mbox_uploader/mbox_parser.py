"""
MBOX file parsing module.
"""

import mailbox
import hashlib
from typing import Iterator, List, Tuple, Optional, Dict
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from pathlib import Path
from datetime import datetime

try:
    from dateutil import parser as date_parser
except ImportError:
    date_parser = None

from . import MboxParseError


class MboxParser:
    """Parser for MBOX format email archive files."""
    
    def __init__(self, mbox_path: str):
        """
        Initialize MBOX parser.
        
        Args:
            mbox_path: Path to the MBOX file
            
        Raises:
            MboxParseError: If MBOX file is invalid or cannot be accessed
        """
        self.mbox_path = Path(mbox_path)
        if not self.mbox_path.exists():
            raise MboxParseError(f"MBOX file not found: {mbox_path}")
        if not self.mbox_path.is_file():
            raise MboxParseError(f"Path is not a file: {mbox_path}")
    
    def parse_mbox(self) -> Iterator[EmailMessage]:
        """
        Parse MBOX file and yield individual email messages.
        Handles encoding issues with error recovery.
        
        Yields:
            EmailMessage: Individual email message from the MBOX file
            
        Raises:
            MboxParseError: If parsing fails
        """
        try:
            mbox = mailbox.mbox(str(self.mbox_path))
            
            for key, msg in mbox.items():
                try:
                    # Validate message before yielding
                    if self._validate_message(msg):
                        yield msg
                    else:
                        # Skip invalid messages but continue processing
                        continue
                except (UnicodeDecodeError, UnicodeError) as e:
                    # Handle encoding errors for individual messages
                    # Skip problematic messages but continue
                    continue
                except Exception as e:
                    # Skip messages with other errors
                    continue
            
            mbox.close()
        except (UnicodeDecodeError, UnicodeError) as e:
            raise MboxParseError(
                f"Failed to parse MBOX file due to encoding error: {e}. "
                "Try converting the file to UTF-8 encoding."
            ) from e
        except Exception as e:
            raise MboxParseError(f"Failed to parse MBOX file: {e}") from e
    
    def get_message_count(self) -> int:
        """
        Get the total number of messages in the MBOX file.
        
        Returns:
            int: Number of messages in the MBOX file
            
        Raises:
            MboxParseError: If counting fails
        """
        try:
            mbox = mailbox.mbox(str(self.mbox_path))
            count = len(mbox)
            mbox.close()
            return count
        except Exception as e:
            raise MboxParseError(f"Failed to count messages: {e}") from e
    
    def validate_mbox(self) -> bool:
        """
        Validate that the file is a valid MBOX format.
        
        Returns:
            bool: True if valid MBOX file, False otherwise
        """
        try:
            mbox = mailbox.mbox(str(self.mbox_path))
            # Try to access at least one message
            if len(mbox) > 0:
                msg = mbox[0]
                # Basic validation: check if it has required structure
                if not isinstance(msg, EmailMessage):
                    return False
            mbox.close()
            return True
        except Exception:
            return False
    
    def _validate_message(self, message: EmailMessage) -> bool:
        """
        Validate message structure and required headers.
        
        Args:
            message: EmailMessage to validate
            
        Returns:
            bool: True if message is valid, False otherwise
        """
        # Check for required headers
        if not message.get('From'):
            return False
        
        # Validate date if present
        date_header = message.get('Date')
        if date_header:
            try:
                parsedate_to_datetime(date_header)
            except (ValueError, TypeError):
                # Try with dateutil if available
                if date_parser:
                    try:
                        date_parser.parse(date_header)
                    except (ValueError, TypeError):
                        # Invalid date, but continue (will use current date)
                        pass
                else:
                    # Invalid date, but continue
                    pass
        
        return True
    
    def extract_metadata(self, message: EmailMessage) -> Dict[str, Optional[str]]:
        """
        Extract metadata from an email message.
        
        Args:
            message: EmailMessage to extract metadata from
            
        Returns:
            Dict containing message metadata
        """
        metadata = {
            'from': message.get('From'),
            'to': message.get('To'),
            'cc': message.get('Cc'),
            'bcc': message.get('Bcc'),
            'subject': message.get('Subject'),
            'date': message.get('Date'),
            'message_id': message.get('Message-ID'),
        }
        
        # Parse date to datetime object
        date_header = message.get('Date')
        if date_header:
            try:
                metadata['date_parsed'] = parsedate_to_datetime(date_header)
            except (ValueError, TypeError):
                # Try with dateutil if available
                if date_parser:
                    try:
                        metadata['date_parsed'] = date_parser.parse(date_header)
                    except (ValueError, TypeError):
                        metadata['date_parsed'] = None
                else:
                    metadata['date_parsed'] = None
        else:
            metadata['date_parsed'] = None
        
        return metadata
    
    def get_message_hash(self, message: EmailMessage) -> str:
        """
        Generate a hash for a message for duplicate detection.
        Uses Message-ID if available, otherwise hashes key headers.
        
        Args:
            message: EmailMessage to hash
            
        Returns:
            str: Hexadecimal hash string
        """
        message_id = message.get('Message-ID')
        if message_id:
            # Use Message-ID as primary identifier
            return hashlib.md5(message_id.encode('utf-8')).hexdigest()
        
        # Fallback: hash key headers
        key_data = (
            message.get('From', ''),
            message.get('To', ''),
            message.get('Subject', ''),
            message.get('Date', ''),
        )
        combined = '|'.join(str(d) for d in key_data)
        return hashlib.md5(combined.encode('utf-8')).hexdigest()
    
    def extract_folder_from_path(self) -> Optional[str]:
        """
        Extract folder/label name from MBOX file path.
        
        Returns:
            Optional[str]: Folder name extracted from path, or None
        """
        # Extract folder name from filename or parent directory
        # Example: /path/to/Inbox.mbox -> "Inbox"
        # Example: /path/to/folder/archive.mbox -> "folder"
        
        # Try filename without extension
        name = self.mbox_path.stem
        if name and name.lower() not in ['mbox', 'mail', 'archive']:
            return name
        
        # Try parent directory name
        parent = self.mbox_path.parent.name
        if parent and parent.lower() not in ['mbox', 'mail', 'archive', 'emails']:
            return parent
        
        return None


def parse_multiple_mboxes(
    mbox_paths: List[str],
    extract_metadata: bool = False
) -> Iterator[Tuple[str, EmailMessage, Optional[Dict]]]:
    """
    Parse multiple MBOX files and yield messages with their source file.
    Supports metadata extraction and message tracking.
    
    Args:
        mbox_paths: List of paths to MBOX files
        extract_metadata: If True, also yield message metadata
        
    Yields:
        Tuple containing:
            - mbox_path (str): Path to source MBOX file
            - message (EmailMessage): Email message object
            - metadata (Optional[Dict]): Message metadata if extract_metadata=True
    """
    for mbox_path in mbox_paths:
        try:
            parser = MboxParser(mbox_path)
            for message in parser.parse_mbox():
                metadata = None
                if extract_metadata:
                    metadata = parser.extract_metadata(message)
                yield (mbox_path, message, metadata)
        except MboxParseError as e:
            # Log error but continue with other files
            # In production, this would be logged
            continue


class MessageWithMetadata:
    """Wrapper class for message with extracted metadata."""
    
    def __init__(
        self,
        message: EmailMessage,
        mbox_path: str,
        metadata: Optional[Dict] = None,
        message_hash: Optional[str] = None
    ):
        """
        Initialize message wrapper.
        
        Args:
            message: EmailMessage object
            mbox_path: Path to source MBOX file
            metadata: Extracted metadata dictionary
            message_hash: Hash for duplicate detection
        """
        self.message = message
        self.mbox_path = mbox_path
        self.metadata = metadata or {}
        self.message_hash = message_hash
    
    def get_folder_name(self) -> Optional[str]:
        """Get folder name extracted from MBOX path."""
        parser = MboxParser(self.mbox_path)
        return parser.extract_folder_from_path()

