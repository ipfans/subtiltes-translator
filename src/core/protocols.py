"""Protocol definitions for the subtitle translator application."""

from __future__ import annotations

import pathlib
from abc import ABC, abstractmethod
from typing import Callable, Protocol

from .types import (
    ConfigDict,
    FileType,
    ProgressCallback,
    SubtitleEntry,
    TranslationRequest,
)


class TranslationEngine(Protocol):
    """Protocol for translation engines following the Strategy pattern."""

    @property
    def name(self) -> str:
        """Human-readable name of the translation engine."""
        ...

    @property
    def is_available(self) -> bool:
        """Check if the engine is properly configured and available."""
        ...

    def validate_configuration(self) -> None:
        """Validate engine configuration. Raises ValueError if invalid."""
        ...

    def translate_chunk(
        self,
        subtitle_entries: list[SubtitleEntry],
        request: TranslationRequest,
    ) -> list[SubtitleEntry]:
        """Translate a chunk of subtitle entries."""
        ...

    def translate_subtitle_file(
        self,
        request: TranslationRequest,
        progress_callback: ProgressCallback | None = None,
    ) -> pathlib.Path:
        """Translate an entire subtitle file and return the output path."""
        ...


class ConfigurationService(Protocol):
    """Protocol for configuration management services."""

    def load_config(self) -> ConfigDict:
        """Load configuration from storage."""
        ...

    def save_config(self, config: ConfigDict) -> None:
        """Save configuration to storage."""
        ...

    def get_api_key(self, engine: str) -> str:
        """Get API key for specified engine."""
        ...

    def set_api_key(self, engine: str, key: str) -> None:
        """Set API key for specified engine."""
        ...

    def get_prompt(self) -> str:
        """Get current translation prompt."""
        ...

    def set_prompt(self, prompt: str) -> None:
        """Set translation prompt."""
        ...

    def clear_cache(self) -> None:
        """Clear configuration cache to force reload."""
        ...


class FileService(Protocol):
    """Protocol for file operations."""

    def get_file_type(self, file_path: pathlib.Path) -> FileType:
        """Determine file type from file extension."""
        ...

    def split_subtitle_file(
        self,
        file_path: pathlib.Path,
        chunk_size: int = 100,
    ) -> list[pathlib.Path]:
        """Split subtitle file into smaller chunks."""
        ...

    def merge_subtitle_files(
        self,
        file_paths: list[pathlib.Path],
        output_path: pathlib.Path,
        file_type: FileType,
    ) -> None:
        """Merge multiple subtitle files into one."""
        ...

    def parse_subtitle_file(
        self,
        file_path: pathlib.Path,
    ) -> list[SubtitleEntry]:
        """Parse subtitle file and return entries."""
        ...

    def write_subtitle_file(
        self,
        entries: list[SubtitleEntry],
        output_path: pathlib.Path,
        file_type: FileType,
    ) -> None:
        """Write subtitle entries to file."""
        ...


class NotificationService(Protocol):
    """Protocol for user notifications."""

    def show_error(
        self,
        message: str,
        action_text: str | None = None,
        on_action: Callable[[], None] | None = None,
    ) -> None:
        """Show error notification to user."""
        ...

    def show_success(self, message: str) -> None:
        """Show success notification to user."""
        ...

    def show_info(self, message: str) -> None:
        """Show informational message to user."""
        ...


class ValidationService(Protocol):
    """Protocol for input validation."""

    def validate_translation_request(
        self,
        request: TranslationRequest,
    ) -> list[str]:
        """Validate translation request and return list of error messages."""
        ...

    def validate_file_path(self, file_path: pathlib.Path) -> bool:
        """Validate file path exists and is accessible."""
        ...

    def validate_api_key(self, api_key: str) -> bool:
        """Validate API key format."""
        ...


class TranslationService(ABC):
    """Abstract base class for translation service coordination."""

    def __init__(
        self,
        config_service: ConfigurationService,
        file_service: FileService,
        notification_service: NotificationService,
        validation_service: ValidationService,
    ) -> None:
        """Initialize translation service with dependencies."""
        self.config_service = config_service
        self.file_service = file_service
        self.notification_service = notification_service
        self.validation_service = validation_service
        self._engines: dict[str, TranslationEngine] = {}

    @abstractmethod
    def register_engine(self, engine: TranslationEngine) -> None:
        """Register a translation engine."""
        ...

    @abstractmethod
    def get_available_engines(self) -> list[str]:
        """Get list of available engine names."""
        ...

    @abstractmethod
    def translate(
        self,
        request: TranslationRequest,
        progress_callback: ProgressCallback | None = None,
    ) -> pathlib.Path:
        """Execute translation using appropriate engine."""
        ...
