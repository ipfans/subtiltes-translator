"""Logging configuration for the subtitle translator application."""

from __future__ import annotations

import logging
import pathlib
import sys
from typing import final


@final
class LoggingConfig:
    """Centralized logging configuration."""

    @staticmethod
    def setup_logging(
        level: str = "INFO",
        log_file: pathlib.Path | str | None = None,
        format_string: str | None = None,
    ) -> None:
        """Setup application logging with console and optional file output."""

        # Default format
        if format_string is None:
            format_string = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

        # Convert level string to logging constant
        numeric_level = getattr(logging, level.upper(), logging.INFO)

        # Create formatter
        formatter = logging.Formatter(format_string)

        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(numeric_level)

        # Clear existing handlers
        root_logger.handlers.clear()

        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(numeric_level)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

        # File handler (optional)
        if log_file:
            log_path = pathlib.Path(log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)

            file_handler = logging.FileHandler(log_path, encoding="utf-8")
            file_handler.setLevel(numeric_level)
            file_handler.setFormatter(formatter)
            root_logger.addHandler(file_handler)

        # Set third-party logger levels to reduce noise
        logging.getLogger("google").setLevel(logging.WARNING)
        logging.getLogger("urllib3").setLevel(logging.WARNING)
        logging.getLogger("httpx").setLevel(logging.WARNING)

    @staticmethod
    def get_logger(name: str) -> logging.Logger:
        """Get a logger instance with the specified name."""
        return logging.getLogger(name)
