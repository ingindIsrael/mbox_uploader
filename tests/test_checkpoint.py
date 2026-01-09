"""
Unit tests for checkpoint system.
"""

import pytest
import json
import tempfile
from pathlib import Path
from datetime import datetime

from mbox_uploader.checkpoint import UploadCheckpoint


class TestUploadCheckpoint:
    """Test cases for UploadCheckpoint class."""
    
    def test_init_new_checkpoint(self, temp_dir):
        """Test initializing new checkpoint."""
        checkpoint_path = temp_dir / "checkpoint.json"
        checkpoint = UploadCheckpoint(str(checkpoint_path))
        
        assert checkpoint.checkpoint_path == checkpoint_path
        assert checkpoint.data["processed_mboxes"] == []
        assert checkpoint.data["processed_messages"] == 0
        assert checkpoint.data["failed_messages"] == []
        assert checkpoint.data["start_time"] is not None
    
    def test_init_existing_checkpoint(self, temp_dir):
        """Test loading existing checkpoint."""
        checkpoint_path = temp_dir / "checkpoint.json"
        
        # Create existing checkpoint
        data = {
            "processed_mboxes": ["test1.mbox", "test2.mbox"],
            "processed_messages": 10,
            "failed_messages": [],
            "message_hashes": ["hash1", "hash2"],
            "last_update": "2024-01-01T12:00:00Z",
            "start_time": "2024-01-01T10:00:00Z"
        }
        with open(checkpoint_path, 'w') as f:
            json.dump(data, f)
        
        checkpoint = UploadCheckpoint(str(checkpoint_path))
        
        assert len(checkpoint.data["processed_mboxes"]) == 2
        assert checkpoint.data["processed_messages"] == 10
        assert len(checkpoint.data["message_hashes"]) == 2
    
    def test_save_checkpoint(self, temp_dir):
        """Test saving checkpoint."""
        checkpoint_path = temp_dir / "checkpoint.json"
        checkpoint = UploadCheckpoint(str(checkpoint_path))
        
        checkpoint.mark_message_processed("hash1")
        checkpoint.save()
        
        assert checkpoint_path.exists()
        with open(checkpoint_path, 'r') as f:
            saved_data = json.load(f)
        
        assert "hash1" in saved_data["message_hashes"]
    
    def test_is_mbox_processed(self, temp_dir):
        """Test checking if MBOX is processed."""
        checkpoint_path = temp_dir / "checkpoint.json"
        checkpoint = UploadCheckpoint(str(checkpoint_path))
        
        assert checkpoint.is_mbox_processed("test.mbox") is False
        
        checkpoint.mark_mbox_processed("test.mbox")
        assert checkpoint.is_mbox_processed("test.mbox") is True
    
    def test_mark_mbox_processed(self, temp_dir):
        """Test marking MBOX as processed."""
        checkpoint_path = temp_dir / "checkpoint.json"
        checkpoint = UploadCheckpoint(str(checkpoint_path))
        
        checkpoint.mark_mbox_processed("test.mbox")
        
        assert "test.mbox" in checkpoint.data["processed_mboxes"]
        assert checkpoint_path.exists()
    
    def test_is_message_processed(self, temp_dir):
        """Test checking if message is processed."""
        checkpoint_path = temp_dir / "checkpoint.json"
        checkpoint = UploadCheckpoint(str(checkpoint_path))
        
        assert checkpoint.is_message_processed("hash1") is False
        
        checkpoint.mark_message_processed("hash1")
        assert checkpoint.is_message_processed("hash1") is True
    
    def test_mark_message_processed(self, temp_dir):
        """Test marking message as processed."""
        checkpoint_path = temp_dir / "checkpoint.json"
        checkpoint = UploadCheckpoint(str(checkpoint_path))
        
        initial_count = checkpoint.data["processed_messages"]
        checkpoint.mark_message_processed("hash1")
        
        assert "hash1" in checkpoint.data["message_hashes"]
        assert checkpoint.data["processed_messages"] == initial_count + 1
    
    def test_add_failed_message(self, temp_dir):
        """Test adding failed message."""
        checkpoint_path = temp_dir / "checkpoint.json"
        checkpoint = UploadCheckpoint(str(checkpoint_path))
        
        checkpoint.add_failed_message(
            "test.mbox",
            5,
            "hash1",
            "Upload failed"
        )
        
        failed = checkpoint.get_failed_messages()
        assert len(failed) == 1
        assert failed[0]["mbox"] == "test.mbox"
        assert failed[0]["index"] == 5
        assert failed[0]["error"] == "Upload failed"
    
    def test_get_stats(self, temp_dir):
        """Test getting checkpoint statistics."""
        checkpoint_path = temp_dir / "checkpoint.json"
        checkpoint = UploadCheckpoint(str(checkpoint_path))
        
        checkpoint.mark_mbox_processed("test.mbox")
        checkpoint.mark_message_processed("hash1")
        checkpoint.add_failed_message("test.mbox", 1, "hash2", "Error")
        
        stats = checkpoint.get_stats()
        
        assert stats["processed_mboxes"] == 1
        assert stats["processed_messages"] == 1
        assert stats["failed_messages"] == 1
        assert stats["start_time"] is not None
    
    def test_clear(self, temp_dir):
        """Test clearing checkpoint."""
        checkpoint_path = temp_dir / "checkpoint.json"
        checkpoint = UploadCheckpoint(str(checkpoint_path))
        
        checkpoint.mark_mbox_processed("test.mbox")
        checkpoint.save()
        
        assert checkpoint_path.exists()
        
        checkpoint.clear()
        
        assert checkpoint.data["processed_mboxes"] == []
        assert checkpoint.data["processed_messages"] == 0
        # File should be deleted
        assert not checkpoint_path.exists()

