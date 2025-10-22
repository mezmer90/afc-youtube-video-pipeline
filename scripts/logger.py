"""
Centralized Logging System for YouTube Video Pipeline Engine
Provides structured logging with file rotation and multiple log levels
"""

import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from datetime import datetime


# Create logs directory
LOGS_DIR = Path(__file__).parent.parent / 'logs'
LOGS_DIR.mkdir(exist_ok=True)


def setup_logger(name: str, log_file: str = None, level=logging.INFO):
    """
    Set up a logger with both file and console handlers.

    Args:
        name: Logger name (e.g., 'api_client', 'research_engine')
        log_file: Optional specific log file name
        level: Logging level (default: INFO)

    Returns:
        Logger instance
    """
    logger = logging.getLogger(name)

    # Prevent duplicate handlers
    if logger.handlers:
        return logger

    logger.setLevel(level)

    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s | %(name)s | %(levelname)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Console handler (stdout)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler with rotation (10MB per file, keep 5 backups)
    if log_file is None:
        log_file = f"{name}.log"

    file_path = LOGS_DIR / log_file
    file_handler = RotatingFileHandler(
        file_path,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


def setup_main_logger():
    """
    Set up the main application logger.
    Logs everything to a daily log file.
    """
    today = datetime.now().strftime('%Y-%m-%d')
    main_log_file = f"app_{today}.log"

    return setup_logger('main', main_log_file, level=logging.DEBUG)


def setup_api_logger():
    """Set up logger for API requests and responses"""
    return setup_logger('api', 'api.log', level=logging.DEBUG)


def setup_error_logger():
    """Set up logger specifically for errors and exceptions"""
    return setup_logger('errors', 'errors.log', level=logging.ERROR)


# Create default loggers
main_logger = setup_main_logger()
api_logger = setup_api_logger()
error_logger = setup_error_logger()


def log_api_request(endpoint: str, method: str, params: dict = None):
    """Log API request"""
    api_logger.info(f"{method} {endpoint} | Params: {params}")


def log_api_response(endpoint: str, status: int, duration: float):
    """Log API response"""
    api_logger.info(f"{endpoint} | Status: {status} | Duration: {duration:.2f}s")


def log_error(error: Exception, context: str = ""):
    """Log error with full traceback"""
    import traceback
    error_logger.error(f"{context} | {str(error)}")
    error_logger.error(traceback.format_exc())


def log_generation_start(component: str, project_id: str):
    """Log start of generation process"""
    main_logger.info(f"[START] {component} generation | Project: {project_id}")


def log_generation_complete(component: str, project_id: str, duration: float):
    """Log completion of generation process"""
    main_logger.info(f"[COMPLETE] {component} generation | Project: {project_id} | Duration: {duration:.2f}s")


def log_generation_error(component: str, project_id: str, error: Exception):
    """Log generation error"""
    main_logger.error(f"[ERROR] {component} generation failed | Project: {project_id} | Error: {str(error)}")
    log_error(error, f"{component} generation")


# Convenience function to get a logger
def get_logger(name: str):
    """Get or create a logger with the given name"""
    return setup_logger(name)


if __name__ == '__main__':
    # Test logging
    print(f"Logs directory: {LOGS_DIR}")
    print(f"Log files will be created in: {LOGS_DIR.absolute()}\n")

    main_logger.info("Testing main logger")
    api_logger.info("Testing API logger")
    error_logger.error("Testing error logger")

    print("\n✅ Logging system initialized!")
    print(f"📁 Logs location: {LOGS_DIR.absolute()}")
    print(f"📝 Main log: app_{datetime.now().strftime('%Y-%m-%d')}.log")
    print(f"📝 API log: api.log")
    print(f"📝 Error log: errors.log")
