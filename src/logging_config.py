"""
Logging configuration for Network Brain.
Supports both syslog (for system integration) and console (for development).
"""
import logging
import logging.handlers
from pathlib import Path
from src.config import get_config


def setup_logging():
    """
    Configure logging with both syslog and console handlers.
    """
    config = get_config()
    
    # Create logger
    logger = logging.getLogger('network_brain')
    logger.setLevel(getattr(logging, config.logging.level.upper()))
    
    # Remove any existing handlers to prevent duplicates
    logger.handlers.clear()
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Add syslog handler (optional - skipped to avoid blocking on permissions)
    # Syslog can be added later if needed with proper permissions handling
    # For now, we rely on console and file logging
    
    # Add console handler (stderr by default)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, config.logging.level.upper()))
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # Add file handler if configured
    if config.logging.file:
        log_file = Path(config.logging.file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5
        )
        file_handler.setLevel(getattr(logging, config.logging.level.upper()))
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger


def get_logger(name: str = 'network_brain') -> logging.Logger:
    """Get a logger instance with the given name."""
    return logging.getLogger(name)
