"""
Integration tests for mbox-uploader.

These tests require actual Gmail credentials and network access.
Run with: pytest tests/test_integration.py -m integration
"""

import pytest
import os
from pathlib import Path

from mbox_uploader.mbox_parser import MboxParser
from mbox_uploader.imap_client import ImapUploader
from mbox_uploader.checkpoint import UploadCheckpoint
from mbox_uploader.validator import validate_upload_operation


@pytest.mark.integration
@pytest.mark.skipif(
    not os.getenv('GMAIL_EMAIL') or not os.getenv('GMAIL_PASSWORD'),
    reason="Gmail credentials not provided in environment"
)
class TestIntegration:
    """Integration tests with real Gmail account."""
    
    @pytest.fixture
    def gmail_credentials(self):
        """Get Gmail credentials from environment."""
        email = os.getenv('GMAIL_EMAIL')
        password = os.getenv('GMAIL_PASSWORD')
        return email, password
    
    def test_imap_connection(self, gmail_credentials):
        """Test connecting to real Gmail IMAP server."""
        email, password = gmail_credentials
        uploader = ImapUploader(email, password)
        
        try:
            uploader.connect()
            assert uploader.is_connected() is True
            
            # Test listing folders
            folders = uploader.list_folders()
            assert 'INBOX' in folders
            
        finally:
            uploader.disconnect()
    
    def test_validate_credentials(self, gmail_credentials):
        """Test credential validation with real account."""
        email, password = gmail_credentials
        uploader = ImapUploader(email, password)
        
        is_valid, error = uploader.validate_credentials()
        assert is_valid is True
        assert error == ""
    
    def test_create_folder(self, gmail_credentials):
        """Test creating folder on real Gmail account."""
        email, password = gmail_credentials
        uploader = ImapUploader(email, password)
        
        try:
            uploader.connect()
            
            # Create test folder
            folder_name = "TestFolder_Integration"
            result = uploader.create_folder(folder_name)
            assert result is True
            
            # Verify folder exists
            folders = uploader.list_folders()
            assert folder_name in folders
            
        finally:
            uploader.disconnect()
    
    @pytest.mark.skip(reason="Requires actual MBOX file and may upload test emails")
    def test_upload_single_message(self, gmail_credentials, sample_email_message):
        """Test uploading a single message to real Gmail."""
        email, password = gmail_credentials
        uploader = ImapUploader(email, password)
        
        try:
            uploader.connect()
            
            # Upload to test folder
            result = uploader.upload_message(
                sample_email_message,
                folder="TestFolder_Integration"
            )
            assert result is True
            
        finally:
            uploader.disconnect()
    
    @pytest.mark.skip(reason="Requires actual MBOX file")
    def test_validate_upload_operation(self, gmail_credentials, sample_mbox_file):
        """Test full upload validation with real account."""
        email, password = gmail_credentials
        uploader = ImapUploader(email, password)
        
        try:
            uploader.connect()
            
            checkpoint_path = Path(".test_checkpoint.json")
            all_valid, errors = validate_upload_operation(
                [str(sample_mbox_file)],
                uploader,
                str(checkpoint_path)
            )
            
            # Cleanup
            if checkpoint_path.exists():
                checkpoint_path.unlink()
            
        finally:
            uploader.disconnect()

