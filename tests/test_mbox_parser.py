"""
Unit tests for MboxParser.
"""

import pytest
from pathlib import Path
from email.message import EmailMessage

from mbox_uploader.mbox_parser import MboxParser, parse_multiple_mboxes, MessageWithMetadata
from mbox_uploader import MboxParseError


class TestMboxParser:
    """Test cases for MboxParser class."""
    
    def test_init_valid_file(self, sample_mbox_file):
        """Test initialization with valid MBOX file."""
        parser = MboxParser(str(sample_mbox_file))
        assert parser.mbox_path == Path(sample_mbox_file)
    
    def test_init_nonexistent_file(self, temp_dir):
        """Test initialization with non-existent file."""
        nonexistent = temp_dir / "nonexistent.mbox"
        with pytest.raises(MboxParseError, match="not found"):
            MboxParser(str(nonexistent))
    
    def test_init_directory(self, temp_dir):
        """Test initialization with directory instead of file."""
        with pytest.raises(MboxParseError, match="not a file"):
            MboxParser(str(temp_dir))
    
    def test_get_message_count(self, sample_mbox_file):
        """Test getting message count."""
        parser = MboxParser(str(sample_mbox_file))
        count = parser.get_message_count()
        assert count == 3
    
    def test_get_message_count_empty(self, empty_mbox_file):
        """Test getting message count from empty file."""
        parser = MboxParser(str(empty_mbox_file))
        count = parser.get_message_count()
        assert count == 0
    
    def test_validate_mbox_valid(self, sample_mbox_file):
        """Test validation of valid MBOX file."""
        parser = MboxParser(str(sample_mbox_file))
        assert parser.validate_mbox() is True
    
    def test_validate_mbox_empty(self, empty_mbox_file):
        """Test validation of empty MBOX file."""
        parser = MboxParser(str(empty_mbox_file))
        assert parser.validate_mbox() is True  # Empty is still valid
    
    def test_parse_mbox(self, sample_mbox_file):
        """Test parsing MBOX file."""
        parser = MboxParser(str(sample_mbox_file))
        messages = list(parser.parse_mbox())
        assert len(messages) == 3
        assert all(isinstance(msg, EmailMessage) for msg in messages)
    
    def test_parse_mbox_empty(self, empty_mbox_file):
        """Test parsing empty MBOX file."""
        parser = MboxParser(str(empty_mbox_file))
        messages = list(parser.parse_mbox())
        assert len(messages) == 0
    
    def test_extract_metadata(self, sample_mbox_file):
        """Test metadata extraction."""
        parser = MboxParser(str(sample_mbox_file))
        messages = list(parser.parse_mbox())
        metadata = parser.extract_metadata(messages[0])
        
        assert 'from' in metadata
        assert 'to' in metadata
        assert 'subject' in metadata
        assert 'date' in metadata
        assert metadata['from'] is not None
    
    def test_get_message_hash(self, sample_mbox_file):
        """Test message hash generation."""
        parser = MboxParser(str(sample_mbox_file))
        messages = list(parser.parse_mbox())
        hash1 = parser.get_message_hash(messages[0])
        hash2 = parser.get_message_hash(messages[1])
        
        assert isinstance(hash1, str)
        assert len(hash1) == 32  # MD5 hash length
        assert hash1 != hash2  # Different messages should have different hashes
    
    def test_extract_folder_from_path(self, temp_dir):
        """Test folder extraction from path."""
        # Test with filename
        mbox_path = temp_dir / "Inbox.mbox"
        mbox_path.touch()
        parser = MboxParser(str(mbox_path))
        folder = parser.extract_folder_from_path()
        assert folder == "Inbox"
        
        # Test with parent directory
        folder_dir = temp_dir / "Archive" / "archive.mbox"
        folder_dir.parent.mkdir()
        folder_dir.touch()
        parser2 = MboxParser(str(folder_dir))
        folder2 = parser2.extract_folder_from_path()
        assert folder2 == "Archive"


class TestParseMultipleMboxes:
    """Test cases for parse_multiple_mboxes function."""
    
    def test_parse_multiple_mboxes(self, sample_mbox_file, temp_dir):
        """Test parsing multiple MBOX files."""
        # Create second MBOX file
        mbox_path2 = temp_dir / "test2.mbox"
        import mailbox
        mbox2 = mailbox.mbox(str(mbox_path2))
        from email.message import EmailMessage
        msg = EmailMessage()
        msg['From'] = 'sender@example.com'
        msg['To'] = 'recipient@example.com'
        msg['Subject'] = 'Test'
        msg.set_content('Test')
        mbox2.add(msg)
        mbox2.close()
        
        results = list(parse_multiple_mboxes([
            str(sample_mbox_file),
            str(mbox_path2)
        ]))
        
        assert len(results) == 4  # 3 from first, 1 from second
        assert all(isinstance(r, tuple) and len(r) == 3 for r in results)
    
    def test_parse_multiple_mboxes_with_metadata(self, sample_mbox_file):
        """Test parsing multiple MBOX files with metadata."""
        results = list(parse_multiple_mboxes(
            [str(sample_mbox_file)],
            extract_metadata=True
        ))
        
        assert len(results) == 3
        for mbox_path, message, metadata in results:
            assert mbox_path == str(sample_mbox_file)
            assert isinstance(message, EmailMessage)
            assert isinstance(metadata, dict)
            assert 'from' in metadata


class TestMessageWithMetadata:
    """Test cases for MessageWithMetadata class."""
    
    def test_message_with_metadata(self, sample_email_message, temp_dir):
        """Test MessageWithMetadata wrapper."""
        mbox_path = temp_dir / "test.mbox"
        mbox_path.touch()
        
        wrapper = MessageWithMetadata(
            message=sample_email_message,
            mbox_path=str(mbox_path),
            metadata={'from': 'test@example.com'},
            message_hash='test_hash'
        )
        
        assert wrapper.message == sample_email_message
        assert wrapper.mbox_path == str(mbox_path)
        assert wrapper.metadata['from'] == 'test@example.com'
        assert wrapper.message_hash == 'test_hash'
    
    def test_get_folder_name(self, sample_email_message, temp_dir):
        """Test folder name extraction from wrapper."""
        mbox_path = temp_dir / "Archive" / "archive.mbox"
        mbox_path.parent.mkdir()
        mbox_path.touch()
        
        wrapper = MessageWithMetadata(
            message=sample_email_message,
            mbox_path=str(mbox_path)
        )
        
        folder = wrapper.get_folder_name()
        assert folder == "Archive"

