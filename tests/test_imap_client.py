"""
Unit tests for ImapUploader (with mocks).
"""

import pytest
from unittest.mock import MagicMock, patch, Mock
import imaplib
import socket

from mbox_uploader.imap_client import ImapUploader
from mbox_uploader import (
    ImapConnectionError,
    ImapAuthenticationError,
    ImapUploadError,
)


class TestImapUploader:
    """Test cases for ImapUploader class."""
    
    def test_init(self):
        """Test ImapUploader initialization."""
        uploader = ImapUploader(
            email='test@gmail.com',
            password='app_password',
            host='imap.gmail.com',
            port=993
        )
        assert uploader.email == 'test@gmail.com'
        assert uploader.password == 'app_password'
        assert uploader.host == 'imap.gmail.com'
        assert uploader.port == 993
        assert uploader.imap is None
        assert uploader._connected is False
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_connect_success(self, mock_imap_class, sample_email_message):
        """Test successful connection."""
        mock_imap = MagicMock()
        mock_imap.login.return_value = ('OK', [b'Login successful'])
        mock_imap.socket.return_value = MagicMock()
        mock_imap_class.return_value = mock_imap
        
        uploader = ImapUploader('test@gmail.com', 'password')
        uploader.connect()
        
        assert uploader._connected is True
        assert uploader.imap is not None
        mock_imap.login.assert_called_once()
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_connect_authentication_failure(self, mock_imap_class):
        """Test connection with authentication failure."""
        mock_imap = MagicMock()
        mock_imap.login.return_value = ('NO', [b'Authentication failed'])
        mock_imap.socket.return_value = MagicMock()
        mock_imap_class.return_value = mock_imap
        
        uploader = ImapUploader('test@gmail.com', 'wrong_password')
        
        with pytest.raises(ImapAuthenticationError):
            uploader.connect()
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_connect_connection_error(self, mock_imap_class):
        """Test connection with network error."""
        mock_imap_class.side_effect = socket.error("Connection refused")
        
        uploader = ImapUploader('test@gmail.com', 'password')
        
        with pytest.raises(ImapConnectionError):
            uploader.connect()
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_disconnect(self, mock_imap_class):
        """Test disconnection."""
        mock_imap = MagicMock()
        mock_imap.login.return_value = ('OK', [b'Login successful'])
        mock_imap.socket.return_value = MagicMock()
        mock_imap_class.return_value = mock_imap
        
        uploader = ImapUploader('test@gmail.com', 'password')
        uploader.connect()
        uploader.disconnect()
        
        assert uploader._connected is False
        assert uploader.imap is None
        mock_imap.close.assert_called()
        mock_imap.logout.assert_called()
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_is_connected_true(self, mock_imap_class):
        """Test is_connected when connected."""
        mock_imap = MagicMock()
        mock_imap.login.return_value = ('OK', [b'Login successful'])
        mock_imap.noop.return_value = ('OK', [b'NOOP successful'])
        mock_imap.socket.return_value = MagicMock()
        mock_imap_class.return_value = mock_imap
        
        uploader = ImapUploader('test@gmail.com', 'password')
        uploader.connect()
        
        assert uploader.is_connected() is True
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_is_connected_false(self, mock_imap_class):
        """Test is_connected when not connected."""
        uploader = ImapUploader('test@gmail.com', 'password')
        assert uploader.is_connected() is False
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_list_folders(self, mock_imap_class):
        """Test listing folders."""
        mock_imap = MagicMock()
        mock_imap.login.return_value = ('OK', [b'Login successful'])
        mock_imap.list.return_value = ('OK', [
            b'(\\HasNoChildren) "/" "INBOX"',
            b'(\\HasNoChildren) "/" "Sent"'
        ])
        mock_imap.noop.return_value = ('OK', [b'NOOP successful'])
        mock_imap.socket.return_value = MagicMock()
        mock_imap_class.return_value = mock_imap
        
        uploader = ImapUploader('test@gmail.com', 'password')
        uploader.connect()
        
        folders = uploader.list_folders()
        assert 'INBOX' in folders
        assert 'Sent' in folders
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_create_folder(self, mock_imap_class):
        """Test creating folder."""
        mock_imap = MagicMock()
        mock_imap.login.return_value = ('OK', [b'Login successful'])
        mock_imap.create.return_value = ('OK', [b'Folder created'])
        mock_imap.noop.return_value = ('OK', [b'NOOP successful'])
        mock_imap.socket.return_value = MagicMock()
        mock_imap_class.return_value = mock_imap
        
        uploader = ImapUploader('test@gmail.com', 'password')
        uploader.connect()
        
        result = uploader.create_folder('TestFolder')
        assert result is True
        mock_imap.create.assert_called()
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_sanitize_folder_name(self, mock_imap_class):
        """Test folder name sanitization."""
        uploader = ImapUploader('test@gmail.com', 'password')
        
        # Test invalid characters
        assert uploader._sanitize_folder_name('Test/Folder') == 'Test_Folder'
        assert uploader._sanitize_folder_name('Test:Folder') == 'Test_Folder'
        assert uploader._sanitize_folder_name('Test  Folder') == 'Test Folder'
        assert uploader._sanitize_folder_name('') == 'Imported'
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_get_message_size(self, mock_imap_class, sample_email_message):
        """Test getting message size."""
        uploader = ImapUploader('test@gmail.com', 'password')
        size = uploader.get_message_size(sample_email_message)
        assert isinstance(size, int)
        assert size > 0
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_can_upload_message_valid(self, mock_imap_class, sample_email_message):
        """Test can_upload_message with valid message."""
        uploader = ImapUploader('test@gmail.com', 'password')
        can_upload, error = uploader.can_upload_message(sample_email_message)
        assert can_upload is True
        assert error is None
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_upload_message_success(self, mock_imap_class, sample_email_message):
        """Test successful message upload."""
        mock_imap = MagicMock()
        mock_imap.login.return_value = ('OK', [b'Login successful'])
        mock_imap.append.return_value = ('OK', [b'Message appended'])
        mock_imap.list.return_value = ('OK', [b'(\\HasNoChildren) "/" "INBOX"'])
        mock_imap.create.return_value = ('OK', [b'Folder created'])
        mock_imap.noop.return_value = ('OK', [b'NOOP successful'])
        mock_imap.socket.return_value = MagicMock()
        mock_imap_class.return_value = mock_imap
        
        uploader = ImapUploader('test@gmail.com', 'password')
        uploader.connect()
        
        result = uploader.upload_message(sample_email_message, 'INBOX')
        assert result is True
        mock_imap.append.assert_called()
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_upload_message_too_large(self, mock_imap_class):
        """Test upload with message too large."""
        # Create a large message (simulated)
        from email.message import EmailMessage
        large_msg = EmailMessage()
        large_msg['From'] = 'test@example.com'
        large_msg.set_content('x' * (25 * 1024 * 1024))  # 25MB content
        
        uploader = ImapUploader('test@gmail.com', 'password')
        uploader._max_message_size = 24 * 1024 * 1024  # 24MB limit
        
        with pytest.raises(ImapUploadError, match="too large"):
            uploader.upload_message(large_msg)
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_upload_message_not_connected(self, mock_imap_class, sample_email_message):
        """Test upload when not connected."""
        uploader = ImapUploader('test@gmail.com', 'password')
        
        with pytest.raises(ImapConnectionError):
            uploader.upload_message(sample_email_message)
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_context_manager(self, mock_imap_class):
        """Test context manager usage."""
        mock_imap = MagicMock()
        mock_imap.login.return_value = ('OK', [b'Login successful'])
        mock_imap.noop.return_value = ('OK', [b'NOOP successful'])
        mock_imap.socket.return_value = MagicMock()
        mock_imap_class.return_value = mock_imap
        
        with ImapUploader('test@gmail.com', 'password') as uploader:
            assert uploader._connected is True
        
        assert uploader._connected is False
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_validate_credentials_success(self, mock_imap_class):
        """Test credential validation success."""
        mock_imap = MagicMock()
        mock_imap.login.return_value = ('OK', [b'Login successful'])
        mock_imap.noop.return_value = ('OK', [b'NOOP successful'])
        mock_imap.socket.return_value = MagicMock()
        mock_imap_class.return_value = mock_imap
        
        uploader = ImapUploader('test@gmail.com', 'password')
        is_valid, error = uploader.validate_credentials()
        
        assert is_valid is True
        assert error == ""
    
    @patch('mbox_uploader.imap_client.imaplib.IMAP4_SSL')
    def test_validate_credentials_failure(self, mock_imap_class):
        """Test credential validation failure."""
        mock_imap = MagicMock()
        mock_imap.login.return_value = ('NO', [b'Authentication failed'])
        mock_imap.socket.return_value = MagicMock()
        mock_imap_class.return_value = mock_imap
        
        uploader = ImapUploader('test@gmail.com', 'wrong_password')
        is_valid, error = uploader.validate_credentials()
        
        assert is_valid is False
        assert "Authentication" in error

