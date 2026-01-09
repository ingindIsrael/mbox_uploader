"""
Configuration management module.
"""

import os
import json
from typing import Dict, Optional, Tuple
from pathlib import Path

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


class Config:
    """Manages configuration from multiple sources with priority."""
    
    def __init__(self):
        """Initialize configuration manager."""
        self.config_file_path = Path.home() / '.mbox_uploader' / 'config.yaml'
        self._config = {}
        self._load_config_file()
    
    def _load_config_file(self) -> None:
        """Load configuration from file if it exists."""
        if self.config_file_path.exists():
            try:
                with open(self.config_file_path, 'r') as f:
                    if self.config_file_path.suffix in ['.yaml', '.yml']:
                        if HAS_YAML:
                            self._config = yaml.safe_load(f) or {}
                        else:
                            # YAML not available, try JSON instead
                            self._config = json.load(f) or {}
                    elif self.config_file_path.suffix == '.json':
                        self._config = json.load(f) or {}
            except Exception:
                # If config file is invalid, ignore it
                self._config = {}
    
    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """
        Get configuration value with priority: env var > config file > default.
        
        Args:
            key: Configuration key
            default: Default value if not found
            
        Returns:
            Configuration value or default
        """
        # Priority 1: Environment variable
        env_key = key.upper().replace('-', '_')
        env_value = os.getenv(env_key)
        if env_value:
            return env_value
        
        # Priority 2: Config file
        if key in self._config:
            return str(self._config[key])
        
        # Priority 3: Default
        return default
    
    def get_email(self) -> Optional[str]:
        """Get Gmail email from config."""
        return self.get('email') or os.getenv('GMAIL_EMAIL')
    
    def get_password(self) -> Optional[str]:
        """Get Gmail password from config."""
        return self.get('password') or os.getenv('GMAIL_PASSWORD')
    
    def get_folder(self, default: str = 'INBOX') -> str:
        """Get target folder from config."""
        return self.get('folder', default) or default
    
    def get_checkpoint_path(self, default: str = '.upload_checkpoint.json') -> str:
        """Get checkpoint file path from config."""
        return self.get('checkpoint', default) or default


def get_config() -> Config:
    """Get global configuration instance."""
    return Config()
