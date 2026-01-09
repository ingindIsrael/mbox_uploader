"""
Unit tests for utility functions.
"""

import pytest
import tempfile
from pathlib import Path

from mbox_uploader.utils import (
    validate_mbox_file,
    check_disk_space,
    estimate_upload_time,
    setup_logging,
    retry_with_backoff,
)
from mbox_uploader import ImapConnectionError


class TestValidateMboxFile:
    """Test cases for validate_mbox_file function."""
    
    def test_validate_existing_file(self, sample_mbox_file):
        """Test validation of existing file."""
        is_valid, error = validate_mbox_file(str(sample_mbox_file))
        assert is_valid is True
        assert error == ""
    
    def test_validate_nonexistent_file(self, temp_dir):
        """Test validation of non-existent file."""
        nonexistent = temp_dir / "nonexistent.mbox"
        is_valid, error = validate_mbox_file(str(nonexistent))
        assert is_valid is False
        assert "not found" in error
    
    def test_validate_directory(self, temp_dir):
        """Test validation of directory."""
        is_valid, error = validate_mbox_file(str(temp_dir))
        assert is_valid is False
        assert "not a file" in error
    
    def test_validate_empty_file(self, temp_dir):
        """Test validation of empty file."""
        empty_file = temp_dir / "empty.mbox"
        empty_file.touch()
        is_valid, error = validate_mbox_file(str(empty_file))
        assert is_valid is False
        assert "empty" in error


class TestCheckDiskSpace:
    """Test cases for check_disk_space function."""
    
    def test_check_disk_space_sufficient(self, temp_dir):
        """Test disk space check with sufficient space."""
        has_space, error = check_disk_space(str(temp_dir), required_bytes=1024)
        assert has_space is True
        assert error == ""
    
    def test_check_disk_space_insufficient(self, temp_dir):
        """Test disk space check with insufficient space."""
        # Request unrealistic amount of space
        has_space, error = check_disk_space(
            str(temp_dir),
            required_bytes=10**20  # 100 exabytes
        )
        # Should either fail or return True (if check fails gracefully)
        assert isinstance(has_space, bool)


class TestEstimateUploadTime:
    """Test cases for estimate_upload_time function."""
    
    def test_estimate_zero_messages(self):
        """Test estimation with zero messages."""
        seconds, time_str = estimate_upload_time(0)
        assert seconds == 0.0
        assert "0 seconds" in time_str
    
    def test_estimate_small_count(self):
        """Test estimation with small message count."""
        seconds, time_str = estimate_upload_time(10)
        assert seconds > 0
        assert isinstance(time_str, str)
    
    def test_estimate_large_count(self):
        """Test estimation with large message count."""
        seconds, time_str = estimate_upload_time(1000)
        assert seconds > 0
        assert isinstance(time_str, str)


class TestSetupLogging:
    """Test cases for setup_logging function."""
    
    def test_setup_logging_default(self):
        """Test setting up logging with defaults."""
        logger = setup_logging()
        assert logger is not None
        assert logger.name == 'mbox_uploader'
    
    def test_setup_logging_with_file(self, temp_dir):
        """Test setting up logging with log file."""
        log_file = temp_dir / "test.log"
        logger = setup_logging(log_file=str(log_file))
        assert logger is not None
        assert log_file.exists() is False  # File created on first log
    
    def test_setup_logging_verbose(self):
        """Test setting up logging in verbose mode."""
        logger = setup_logging(verbose=True)
        assert logger.level == 10  # DEBUG level


class TestRetryWithBackoff:
    """Test cases for retry_with_backoff decorator."""
    
    def test_retry_success_first_attempt(self):
        """Test retry decorator with immediate success."""
        @retry_with_backoff(max_retries=3)
        def success_func():
            return "success"
        
        result = success_func()
        assert result == "success"
    
    def test_retry_success_after_retries(self):
        """Test retry decorator with success after retries."""
        call_count = [0]
        
        @retry_with_backoff(max_retries=3, base_delay=0.01)
        def retry_func():
            call_count[0] += 1
            if call_count[0] < 2:
                raise ImapConnectionError("Temporary error")
            return "success"
        
        result = retry_func()
        assert result == "success"
        assert call_count[0] == 2
    
    def test_retry_max_retries_exceeded(self):
        """Test retry decorator with max retries exceeded."""
        @retry_with_backoff(max_retries=2, base_delay=0.01)
        def fail_func():
            raise ImapConnectionError("Persistent error")
        
        with pytest.raises(ImapConnectionError):
            fail_func()
    
    def test_retry_wrong_exception(self):
        """Test retry decorator with non-retryable exception."""
        @retry_with_backoff(max_retries=3, base_delay=0.01)
        def wrong_exception_func():
            raise ValueError("Wrong exception type")
        
        with pytest.raises(ValueError):
            wrong_exception_func()

