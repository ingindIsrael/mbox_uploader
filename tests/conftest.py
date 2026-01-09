"""
Pytest configuration and fixtures.
"""

import pytest
import tempfile
import os
from pathlib import Path
from email.message import EmailMessage
from email.utils import formatdate
import mailbox


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_mbox_file(temp_dir):
    """Create a sample MBOX file for testing."""
    mbox_path = temp_dir / "test.mbox"
    mbox = mailbox.mbox(str(mbox_path))
    
    # Create sample messages
    for i in range(3):
        msg = EmailMessage()
        msg['From'] = f'sender{i}@example.com'
        msg['To'] = 'recipient@example.com'
        msg['Subject'] = f'Test Message {i+1}'
        msg['Date'] = formatdate()
        msg.set_content(f'This is test message {i+1}')
        mbox.add(msg)
    
    mbox.close()
    return mbox_path


@pytest.fixture
def empty_mbox_file(temp_dir):
    """Create an empty MBOX file."""
    mbox_path = temp_dir / "empty.mbox"
    mbox = mailbox.mbox(str(mbox_path))
    mbox.close()
    return mbox_path


@pytest.fixture
def malformed_mbox_file(temp_dir):
    """Create a malformed MBOX file."""
    mbox_path = temp_dir / "malformed.mbox"
    # Write invalid content
    with open(mbox_path, 'w') as f:
        f.write("This is not a valid MBOX file\n")
        f.write("Invalid content here\n")
    return mbox_path


@pytest.fixture
def sample_email_message():
    """Create a sample EmailMessage for testing."""
    msg = EmailMessage()
    msg['From'] = 'sender@example.com'
    msg['To'] = 'recipient@example.com'
    msg['Subject'] = 'Test Subject'
    msg['Date'] = formatdate()
    msg.set_content('Test message body')
    return msg


@pytest.fixture
def sample_email_with_attachment():
    """Create a sample EmailMessage with attachment."""
    msg = EmailMessage()
    msg['From'] = 'sender@example.com'
    msg['To'] = 'recipient@example.com'
    msg['Subject'] = 'Test with Attachment'
    msg['Date'] = formatdate()
    
    msg.set_content('This message has an attachment')
    
    # Add attachment
    msg.add_attachment(
        b'Test attachment content',
        maintype='text',
        subtype='plain',
        filename='test.txt'
    )
    
    return msg


@pytest.fixture
def sample_email_invalid_date():
    """Create a sample EmailMessage with invalid date."""
    msg = EmailMessage()
    msg['From'] = 'sender@example.com'
    msg['To'] = 'recipient@example.com'
    msg['Subject'] = 'Test with Invalid Date'
    msg['Date'] = 'Invalid Date String'
    msg.set_content('Test message')
    return msg


@pytest.fixture
def sample_email_no_from():
    """Create a sample EmailMessage without From header."""
    msg = EmailMessage()
    msg['To'] = 'recipient@example.com'
    msg['Subject'] = 'Test without From'
    msg['Date'] = formatdate()
    msg.set_content('Test message')
    return msg


@pytest.fixture
def mock_imap_connection(mocker):
    """Mock IMAP connection."""
    mock_imap = mocker.MagicMock()
    mock_imap.login.return_value = ('OK', [b'Login successful'])
    mock_imap.append.return_value = ('OK', [b'Message appended'])
    mock_imap.list.return_value = ('OK', [b'(\\HasNoChildren) "/" "INBOX"'])
    mock_imap.create.return_value = ('OK', [b'Folder created'])
    mock_imap.noop.return_value = ('OK', [b'NOOP successful'])
    mock_imap.socket.return_value = mocker.MagicMock()
    return mock_imap

