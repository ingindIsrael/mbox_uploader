# Testing Guide

This directory contains the test suite for mbox-uploader.

## Running Tests

### Run all unit tests
```bash
pytest tests/
```

### Run with coverage
```bash
pytest tests/ --cov=mbox_uploader --cov-report=html
```

### Run specific test file
```bash
pytest tests/test_mbox_parser.py
```

### Run specific test
```bash
pytest tests/test_mbox_parser.py::TestMboxParser::test_parse_mbox
```

### Run integration tests (requires Gmail credentials)
```bash
export GMAIL_EMAIL=your-email@gmail.com
export GMAIL_PASSWORD=your-app-password
pytest tests/test_integration.py -m integration
```

### Run only unit tests (skip integration)
```bash
pytest tests/ -m "not integration"
```

## Test Structure

- `conftest.py` - Pytest fixtures and configuration
- `test_mbox_parser.py` - Unit tests for MBOX parsing
- `test_imap_client.py` - Unit tests for IMAP client (mocked)
- `test_checkpoint.py` - Unit tests for checkpoint system
- `test_utils.py` - Unit tests for utility functions
- `test_integration.py` - Integration tests (require real Gmail account)

## Test Fixtures

Common fixtures available in `conftest.py`:
- `temp_dir` - Temporary directory for test files
- `sample_mbox_file` - Sample MBOX file with 3 messages
- `empty_mbox_file` - Empty MBOX file
- `malformed_mbox_file` - Invalid MBOX file
- `sample_email_message` - Sample EmailMessage
- `sample_email_with_attachment` - EmailMessage with attachment
- `sample_email_invalid_date` - EmailMessage with invalid date
- `sample_email_no_from` - EmailMessage without From header
- `mock_imap_connection` - Mocked IMAP connection

## Writing New Tests

1. Create test file: `tests/test_<module_name>.py`
2. Import the module to test
3. Use fixtures from `conftest.py` when possible
4. Use `@pytest.mark.integration` for tests requiring network/Gmail
5. Use `@pytest.mark.skip` for tests that shouldn't run by default

## Example Test

```python
import pytest
from mbox_uploader.mbox_parser import MboxParser

def test_parse_mbox(sample_mbox_file):
    parser = MboxParser(str(sample_mbox_file))
    messages = list(parser.parse_mbox())
    assert len(messages) == 3
```

