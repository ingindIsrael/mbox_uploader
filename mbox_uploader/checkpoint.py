"""
Checkpoint system for resumable uploads.
"""

import json
import logging
from typing import Dict, List, Optional, Set
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)


class UploadCheckpoint:
    """Manages checkpoint state for resumable uploads."""
    
    def __init__(self, checkpoint_path: str):
        """
        Initialize checkpoint manager.
        
        Args:
            checkpoint_path: Path to checkpoint JSON file
        """
        self.checkpoint_path = Path(checkpoint_path)
        self.data: Dict = {
            "processed_mboxes": [],
            "processed_messages": 0,
            "failed_messages": [],
            "message_hashes": set(),  # Track processed message hashes
            "last_update": None,
            "start_time": None,
        }
        self._load()
    
    def _load(self) -> None:
        """Load checkpoint data from file if it exists."""
        if self.checkpoint_path.exists():
            try:
                with open(self.checkpoint_path, 'r') as f:
                    data = json.load(f)
                    self.data.update(data)
                    # Convert message_hashes list back to set
                    if isinstance(self.data.get("message_hashes"), list):
                        self.data["message_hashes"] = set(self.data["message_hashes"])
                    logger.info(f"Loaded checkpoint from {self.checkpoint_path}")
            except Exception as e:
                logger.warning(f"Failed to load checkpoint: {e}. Starting fresh.")
                self.data = {
                    "processed_mboxes": [],
                    "processed_messages": 0,
                    "failed_messages": [],
                    "message_hashes": set(),
                    "last_update": None,
                    "start_time": None,
                }
        else:
            # Initialize start time for new checkpoint
            self.data["start_time"] = datetime.utcnow().isoformat() + "Z"
            logger.info(f"Starting new checkpoint at {self.checkpoint_path}")
    
    def save(self) -> None:
        """Save checkpoint data to file."""
        try:
            # Update timestamp
            self.data["last_update"] = datetime.utcnow().isoformat() + "Z"
            
            # Convert set to list for JSON serialization
            save_data = self.data.copy()
            save_data["message_hashes"] = list(save_data["message_hashes"])
            
            # Ensure directory exists
            self.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Write to file atomically
            temp_path = self.checkpoint_path.with_suffix('.tmp')
            with open(temp_path, 'w') as f:
                json.dump(save_data, f, indent=2)
            
            # Atomic rename
            temp_path.replace(self.checkpoint_path)
            
            logger.debug(f"Checkpoint saved: {self.checkpoint_path}")
        except Exception as e:
            logger.error(f"Failed to save checkpoint: {e}")
    
    def is_mbox_processed(self, mbox_path: str) -> bool:
        """
        Check if an MBOX file has been fully processed.
        
        Args:
            mbox_path: Path to MBOX file
            
        Returns:
            bool: True if MBOX has been processed
        """
        return mbox_path in self.data["processed_mboxes"]
    
    def mark_mbox_processed(self, mbox_path: str) -> None:
        """
        Mark an MBOX file as fully processed.
        
        Args:
            mbox_path: Path to MBOX file
        """
        if mbox_path not in self.data["processed_mboxes"]:
            self.data["processed_mboxes"].append(mbox_path)
            self.save()
    
    def is_message_processed(self, message_hash: str) -> bool:
        """
        Check if a message has been processed (by hash).
        
        Args:
            message_hash: Hash of the message
            
        Returns:
            bool: True if message has been processed
        """
        return message_hash in self.data["message_hashes"]
    
    def mark_message_processed(self, message_hash: str) -> None:
        """
        Mark a message as processed.
        
        Args:
            message_hash: Hash of the message
        """
        self.data["message_hashes"].add(message_hash)
        self.data["processed_messages"] += 1
    
    def add_failed_message(
        self,
        mbox_path: str,
        message_index: int,
        message_hash: str,
        error: str
    ) -> None:
        """
        Record a failed message.
        
        Args:
            mbox_path: Path to source MBOX file
            message_index: Index of message in MBOX file
            message_hash: Hash of the message
            error: Error message
        """
        failed = {
            "mbox": mbox_path,
            "index": message_index,
            "hash": message_hash,
            "error": str(error),
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
        self.data["failed_messages"].append(failed)
        self.save()
    
    def get_failed_messages(self) -> List[Dict]:
        """
        Get list of failed messages.
        
        Returns:
            List[Dict]: List of failed message records
        """
        return self.data["failed_messages"].copy()
    
    def get_stats(self) -> Dict:
        """
        Get checkpoint statistics.
        
        Returns:
            Dict: Statistics dictionary
        """
        return {
            "processed_mboxes": len(self.data["processed_mboxes"]),
            "processed_messages": self.data["processed_messages"],
            "failed_messages": len(self.data["failed_messages"]),
            "start_time": self.data.get("start_time"),
            "last_update": self.data.get("last_update"),
        }
    
    def clear(self) -> None:
        """Clear checkpoint data."""
        self.data = {
            "processed_mboxes": [],
            "processed_messages": 0,
            "failed_messages": [],
            "message_hashes": set(),
            "last_update": None,
            "start_time": datetime.utcnow().isoformat() + "Z",
        }
        if self.checkpoint_path.exists():
            self.checkpoint_path.unlink()
        logger.info("Checkpoint cleared")

