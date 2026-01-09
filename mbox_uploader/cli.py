"""
Command-line interface for mbox uploader.
"""

import argparse
import sys
import os
import time
from typing import List, Optional, Tuple
from pathlib import Path

try:
    from tqdm import tqdm
except ImportError:
    tqdm = None

try:
    from colorama import init, Fore, Style
    init(autoreset=True)
    HAS_COLORAMA = True
    COLOR_RESET = Style.RESET_ALL if hasattr(Style, 'RESET_ALL') else ''
except ImportError:
    HAS_COLORAMA = False
    COLOR_RESET = ''
    # Fallback colors (no-op if colorama not available)
    class Fore:
        GREEN = ''
        RED = ''
        YELLOW = ''
        BLUE = ''
        CYAN = ''
        RESET = ''
    class Style:
        BRIGHT = ''
        RESET_ALL = ''

from . import (
    MboxParseError,
    ImapConnectionError,
    ImapAuthenticationError,
    ImapUploadError,
)
from .config import get_config
from .utils import setup_logging, validate_mbox_file, estimate_upload_time
from .validator import validate_upload_operation
from .checkpoint import UploadCheckpoint
from .mbox_parser import MboxParser, parse_multiple_mboxes
from .imap_client import ImapUploader
from .security import sanitize_path, redact_sensitive_data
from .oauth_client import OAuthClient


def print_colored(message: str, color: str = '') -> None:
    """Print colored message if colorama is available."""
    if HAS_COLORAMA:
        print(f"{color}{message}{COLOR_RESET}")
    else:
        print(message)


def print_success(message: str) -> None:
    """Print success message in green."""
    print_colored(f"✓ {message}", Fore.GREEN)


def print_error(message: str) -> None:
    """Print error message in red."""
    print_colored(f"✗ {message}", Fore.RED)


def print_warning(message: str) -> None:
    """Print warning message in yellow."""
    print_colored(f"⚠ {message}", Fore.YELLOW)


def print_info(message: str) -> None:
    """Print info message in blue."""
    print_colored(f"ℹ {message}", Fore.BLUE)


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description='Upload MBOX email archive files to Gmail',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Upload single MBOX file
  mbox-uploader archive.mbox --email user@gmail.com --password app_password

  # Upload multiple MBOX files with custom folder
  mbox-uploader *.mbox --email user@gmail.com --folder "Imported"

  # Dry-run to validate without uploading
  mbox-uploader archive.mbox --email user@gmail.com --dry-run

  # Resume from checkpoint
  mbox-uploader archive.mbox --email user@gmail.com --resume .upload_checkpoint.json

Environment Variables:
  GMAIL_EMAIL      Gmail email address
  GMAIL_PASSWORD   Gmail app password

Configuration File:
  ~/.mbox_uploader/config.yaml
        """
    )
    
    parser.add_argument(
        'mbox_files',
        nargs='+',
        help='MBOX file path(s) to upload'
    )
    
    parser.add_argument(
        '--email',
        help='Gmail email address (or use GMAIL_EMAIL env var)'
    )
    
    parser.add_argument(
        '--password',
        help='Gmail app password (or use GMAIL_PASSWORD env var). Not needed with --oauth'
    )
    
    parser.add_argument(
        '--oauth',
        action='store_true',
        help='Use OAuth 2.0 authentication instead of password'
    )
    
    parser.add_argument(
        '--client-secret',
        help='Path to OAuth client secret JSON file (from Google Cloud Console)'
    )
    
    parser.add_argument(
        '--folder',
        default='INBOX',
        help='Target Gmail folder/label (default: INBOX)'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Validate without uploading (test mode)'
    )
    
    parser.add_argument(
        '--resume',
        help='Resume from checkpoint file'
    )
    
    parser.add_argument(
        '--checkpoint',
        default='.upload_checkpoint.json',
        help='Checkpoint file path (default: .upload_checkpoint.json)'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Verbose logging (DEBUG level)'
    )
    
    parser.add_argument(
        '--log-file',
        help='Log file path (optional)'
    )
    
    parser.add_argument(
        '--batch-size',
        type=int,
        default=10,
        help='Number of messages to process before saving checkpoint (default: 10)'
    )
    
    parser.add_argument(
        '--host',
        default='imap.gmail.com',
        help='IMAP server hostname (default: imap.gmail.com)'
    )
    
    parser.add_argument(
        '--port',
        type=int,
        default=993,
        help='IMAP server port (default: 993)'
    )
    
    return parser.parse_args()


def get_credentials(args: argparse.Namespace, config) -> Tuple[str, Optional[str]]:
    """
    Get credentials from args, env vars, or config file.
    
    Returns:
        Tuple of (email, password). Password is None if using OAuth.
    """
    email = args.email or config.get_email()
    
    if not email:
        print_error("Email address is required. Use --email or set GMAIL_EMAIL env var.")
        sys.exit(1)
    
    # If using OAuth, password is not needed
    if args.oauth:
        return email, None
    
    # Otherwise, get password
    password = args.password or config.get_password()
    
    if not password:
        print_error("Password is required. Use --password, set GMAIL_PASSWORD env var, or use --oauth for OAuth authentication.")
        sys.exit(1)
    
    return email, password


def setup_oauth_client(args: argparse.Namespace, config, email: str) -> Optional[OAuthClient]:
    """
    Set up OAuth client if OAuth is requested.
    
    Args:
        args: Command-line arguments
        config: Config object
        email: Email address
        
    Returns:
        OAuthClient instance if OAuth is enabled, None otherwise
    """
    if not args.oauth:
        return None
    
    try:
        # Determine client secret file path
        client_secret_file = args.client_secret
        
        if not client_secret_file:
            # Try config file - need to access internal _config
            oauth_config = getattr(config, '_config', {}).get('oauth', {})
            client_secret_file = oauth_config.get('client_secret_file')
        
        if not client_secret_file:
            # Try default location
            default_path = Path.home() / '.mbox_uploader' / 'client_secret.json'
            if default_path.exists():
                client_secret_file = str(default_path)
            else:
                print_error(
                    "OAuth client secret file not found.\n"
                    "Please provide --client-secret path/to/client_secret.json\n"
                    "Or place it at: ~/.mbox_uploader/client_secret.json"
                )
                sys.exit(1)
        
        # Create OAuth client
        oauth_client = OAuthClient.from_client_secret_file(
            client_secret_file=str(Path(client_secret_file).expanduser())
        )
        
        return oauth_client
        
    except ImportError as e:
        print_error(
            f"OAuth libraries not installed: {e}\n"
            "Install with: pip3 install google-auth google-auth-oauthlib google-auth-httplib2"
        )
        sys.exit(1)
    except Exception as e:
        print_error(f"Failed to set up OAuth client: {e}")
        sys.exit(1)


def dry_run_mode(
    mbox_files: List[str],
    uploader: ImapUploader,
    checkpoint: UploadCheckpoint,
    oauth_client: Optional[OAuthClient] = None
) -> None:
    """Perform dry-run validation without uploading."""
    print_info("Running in DRY-RUN mode (no uploads will be performed)")
    if oauth_client:
        print_info("Using OAuth 2.0 authentication")
    print()
    
    # Validate all MBOX files
    all_valid, errors = validate_upload_operation(mbox_files, uploader, checkpoint.checkpoint_path)
    
    if not all_valid:
        print_error("Validation failed:")
        for error in errors:
            print_error(f"  {error}")
        sys.exit(1)
    
    # Count messages
    total_messages = 0
    for mbox_path in mbox_files:
        try:
            parser = MboxParser(mbox_path)
            count = parser.get_message_count()
            total_messages += count
            folder = parser.extract_folder_from_path() or 'INBOX'
            print_info(f"  {mbox_path}: {count} messages → {folder}")
        except Exception as e:
            print_warning(f"  {mbox_path}: Failed to count messages - {e}")
    
    print()
    print_success(f"Dry-run completed: {total_messages} messages would be uploaded")
    print_info("Use without --dry-run to perform actual upload")


def upload_messages(
    mbox_files: List[str],
    uploader: ImapUploader,
    checkpoint: UploadCheckpoint,
    folder: str,
    batch_size: int,
    verbose: bool = False,
    oauth_client: Optional[OAuthClient] = None
) -> dict:
    """
    Upload messages from MBOX files.
    
    Returns:
        Dict with upload statistics
    """
    stats = {
        'total': 0,
        'uploaded': 0,
        'failed': 0,
        'skipped': 0,
        'start_time': time.time(),
    }
    
    # Count total messages
    print_info("Counting messages...")
    total_messages = 0
    for mbox_path in mbox_files:
        if checkpoint.is_mbox_processed(mbox_path):
            if verbose:
                print_info(f"  {mbox_path}: Already processed (skipping)")
            continue
        try:
            parser = MboxParser(mbox_path)
            count = parser.get_message_count()
            total_messages += count
            if verbose:
                print_info(f"  {mbox_path}: {count} messages")
        except Exception as e:
            print_warning(f"  {mbox_path}: Failed to count - {e}")
    
    stats['total'] = total_messages
    
    if total_messages == 0:
        print_info("No messages to upload")
        return stats
    
    # Create progress bar
    if tqdm:
        pbar = tqdm(
            total=total_messages,
            desc="Uploading",
            unit="msg",
            bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]'
        )
    else:
        pbar = None
        print_info(f"Uploading {total_messages} messages...")
    
    try:
        # Process each MBOX file
        for mbox_path in mbox_files:
            if checkpoint.is_mbox_processed(mbox_path):
                continue
            
            # Get folder for this MBOX file
            parser = MboxParser(mbox_path)
            mbox_folder = parser.extract_folder_from_path() or folder
            
            message_index = 0
            batch_count = 0
            
            # Process messages
            for message in parser.parse_mbox():
                message_index += 1
                
                # Get message hash for duplicate detection
                message_hash = parser.get_message_hash(message)
                
                # Check if already processed
                if checkpoint.is_message_processed(message_hash):
                    stats['skipped'] += 1
                    if pbar:
                        pbar.update(1)
                    continue
                
                # Upload message
                try:
                    uploader.upload_message(message, mbox_folder)
                    checkpoint.mark_message_processed(message_hash)
                    stats['uploaded'] += 1
                    batch_count += 1
                    
                    # Save checkpoint every batch_size messages
                    if batch_count >= batch_size:
                        checkpoint.save()
                        batch_count = 0
                    
                except (ImapUploadError, ImapConnectionError) as e:
                    error_str = str(e).lower()
                    
                    # Handle OAuth token expiry during upload
                    if oauth_client and ('expired' in error_str or 'invalid' in error_str or '401' in error_str):
                        try:
                            if verbose:
                                print_warning(f"OAuth token expired, refreshing...")
                            # Refresh token
                            new_token = oauth_client.refresh_access_token()
                            uploader.update_oauth_token(new_token)
                            # Retry upload
                            uploader.upload_message(message, mbox_folder)
                            checkpoint.mark_message_processed(message_hash)
                            stats['uploaded'] += 1
                            batch_count += 1
                            if verbose:
                                print_info(f"Retry successful after token refresh")
                            continue
                        except Exception as refresh_error:
                            if verbose:
                                print_error(f"Token refresh failed: {refresh_error}")
                            # Fall through to error handling
                    
                    stats['failed'] += 1
                    checkpoint.add_failed_message(
                        mbox_path,
                        message_index,
                        message_hash,
                        str(e)
                    )
                    if verbose:
                        print_warning(f"Failed to upload message {message_index} from {mbox_path}: {e}")
                
                if pbar:
                    pbar.update(1)
            
            # Mark MBOX as processed
            checkpoint.mark_mbox_processed(mbox_path)
            checkpoint.save()
        
    finally:
        if pbar:
            pbar.close()
    
    stats['end_time'] = time.time()
    stats['duration'] = stats['end_time'] - stats['start_time']
    
    return stats


def print_summary(stats: dict, checkpoint: UploadCheckpoint) -> None:
    """Print upload summary report."""
    print()
    print_colored("=" * 60, Fore.CYAN)
    print_colored("Upload Summary", Fore.CYAN + Style.BRIGHT)
    print_colored("=" * 60, Fore.CYAN)
    print()
    
    print_info(f"Total messages: {stats['total']}")
    print_success(f"Successfully uploaded: {stats['uploaded']}")
    
    if stats['skipped'] > 0:
        print_warning(f"Skipped (already processed): {stats['skipped']}")
    
    if stats['failed'] > 0:
        print_error(f"Failed: {stats['failed']}")
        failed_messages = checkpoint.get_failed_messages()
        if failed_messages:
            print()
            print_warning("Failed messages:")
            for failed in failed_messages[:10]:  # Show first 10
                print_warning(f"  {failed['mbox']} (index {failed['index']}): {failed['error']}")
            if len(failed_messages) > 10:
                print_warning(f"  ... and {len(failed_messages) - 10} more")
    
    if stats.get('duration'):
        duration = stats['duration']
        if duration < 60:
            time_str = f"{duration:.1f} seconds"
        elif duration < 3600:
            time_str = f"{int(duration / 60)}m {int(duration % 60)}s"
        else:
            time_str = f"{int(duration / 3600)}h {int((duration % 3600) / 60)}m"
        print_info(f"Time taken: {time_str}")
        
        if stats['uploaded'] > 0:
            rate = stats['uploaded'] / duration
            print_info(f"Upload rate: {rate:.1f} messages/second")
    
    print()
    print_info(f"Checkpoint file: {checkpoint.checkpoint_path}")
    print_colored("=" * 60, Fore.CYAN)
    print()


def main() -> None:
    """Main entry point for mbox-uploader command."""
    args = parse_arguments()
    
    # Setup logging
    logger = setup_logging(
        log_file=args.log_file,
        verbose=args.verbose
    )
    
    # Get configuration
    config = get_config()
    
    # Get credentials
    email, password = get_credentials(args, config)
    
    # Set up OAuth if requested
    oauth_client = setup_oauth_client(args, config, email)
    
    # Get folder
    folder = args.folder or config.get_folder()
    
    # Get checkpoint path
    checkpoint_path = args.resume or args.checkpoint
    checkpoint = UploadCheckpoint(checkpoint_path)
    
    # Create IMAP uploader with OAuth or password
    if oauth_client:
        # OAuth authentication
        if not oauth_client.is_authenticated():
            print_info("OAuth authentication required")
            print_info(f"Make sure you select the correct account: {email}")
            try:
                oauth_client.authenticate(email=email)  # Pass email to pre-select account
                print_success("OAuth authentication successful!")
            except KeyboardInterrupt:
                print_warning("\nAuthentication cancelled by user")
                sys.exit(130)
            except Exception as e:
                print_error(f"OAuth authentication failed: {e}")
                sys.exit(1)
        
        # Get valid access token
        try:
            access_token = oauth_client.get_valid_access_token()
        except Exception as e:
            print_error(f"Failed to get OAuth token: {e}")
            print_info("Try re-authenticating: delete ~/.mbox_uploader/tokens.json and run again")
            sys.exit(1)
        
        # Create callback to refresh OAuth token when needed
        def refresh_token_callback():
            """Callback to refresh OAuth token when it expires."""
            try:
                return oauth_client.get_valid_access_token()
            except Exception as e:
                logger.error(f"Failed to refresh token: {e}")
                raise
        
        uploader = ImapUploader(
            email=email,
            oauth_token=access_token,
            oauth_token_refresh_callback=refresh_token_callback,
            host=args.host,
            port=args.port
        )
    else:
        # Password authentication (existing flow)
        uploader = ImapUploader(
            email=email,
            password=password,
            host=args.host,
            port=args.port
        )
    
    # Validate and sanitize MBOX file paths
    sanitized_mbox_files = []
    for mbox_path in args.mbox_files:
        try:
            sanitized = sanitize_path(mbox_path)
            sanitized_mbox_files.append(sanitized)
        except ValueError as e:
            print_error(f"Invalid path {mbox_path}: {e}")
            sys.exit(1)
        
        is_valid, error_msg = validate_mbox_file(sanitized)
        if not is_valid:
            print_error(f"{sanitized}: {error_msg}")
            sys.exit(1)
    
    args.mbox_files = sanitized_mbox_files
    
    # Dry-run mode
    if args.dry_run:
        try:
            uploader.connect()
            dry_run_mode(args.mbox_files, uploader, checkpoint, oauth_client)
        except (ImapConnectionError, ImapAuthenticationError) as e:
            print_error(f"Connection failed: {e}")
            if oauth_client and "expired" in str(e).lower():
                print_info("OAuth token may be expired. Try deleting ~/.mbox_uploader/tokens.json and re-authenticating")
            sys.exit(1)
        finally:
            uploader.disconnect()
        return
    
    # Pre-flight validation
    print_info("Performing pre-flight checks...")
    all_valid, errors = validate_upload_operation(
        args.mbox_files,
        uploader,
        checkpoint_path
    )
    
    if not all_valid:
        print_error("Pre-flight checks failed:")
        for error in errors:
            print_error(f"  {error}")
        sys.exit(1)
    
    print_success("All pre-flight checks passed")
    print()
    
    # Connect to IMAP
    try:
        print_info("Connecting to Gmail...")
        uploader.connect()
        print_success("Connected to Gmail")
        print()
    except (ImapConnectionError, ImapAuthenticationError) as e:
        print_error(f"Failed to connect: {e}")
        sys.exit(1)
    
    # Upload messages
    try:
        stats = upload_messages(
            args.mbox_files,
            uploader,
            checkpoint,
            folder,
            args.batch_size,
            args.verbose,
            oauth_client=oauth_client  # Pass for token refresh
        )
        
        # Print summary
        print_summary(stats, checkpoint)
        
        # Exit with error code if there were failures
        if stats['failed'] > 0:
            sys.exit(1)
        
    except KeyboardInterrupt:
        print()
        print_warning("Upload interrupted by user")
        checkpoint.save()
        print_info(f"Progress saved to {checkpoint.checkpoint_path}")
        print_info("Use --resume to continue from checkpoint")
        sys.exit(130)
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        checkpoint.save()
        sys.exit(1)
    finally:
        uploader.disconnect()


if __name__ == '__main__':
    main()
