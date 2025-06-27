"""Custom exception hierarchy for the subtitle translator application."""

from __future__ import annotations


class SubtitleTranslatorError(Exception):
    """Base exception for all subtitle translator errors."""

    def __init__(self, message: str, cause: Exception | None = None) -> None:
        """Initialize exception with message and optional cause."""
        super().__init__(message)
        self.message = message
        self.cause = cause


class ConfigurationError(SubtitleTranslatorError):
    """Raised when there are configuration-related errors."""

    pass


class TranslationEngineError(SubtitleTranslatorError):
    """Base exception for translation engine errors."""

    def __init__(
        self,
        message: str,
        engine_name: str | None = None,
        cause: Exception | None = None,
    ) -> None:
        """Initialize with engine information."""
        super().__init__(message, cause)
        self.engine_name = engine_name


class EngineNotAvailableError(TranslationEngineError):
    """Raised when a translation engine is not available or configured."""

    pass


class EngineConfigurationError(TranslationEngineError):
    """Raised when a translation engine has invalid configuration."""

    pass


class APIError(TranslationEngineError):
    """Raised when there are API-related errors."""

    def __init__(
        self,
        message: str,
        engine_name: str | None = None,
        status_code: int | None = None,
        cause: Exception | None = None,
    ) -> None:
        """Initialize with API error details."""
        super().__init__(message, engine_name, cause)
        self.status_code = status_code


class RateLimitError(APIError):
    """Raised when API rate limits are exceeded."""

    def __init__(
        self,
        message: str,
        engine_name: str | None = None,
        retry_after: int | None = None,
        cause: Exception | None = None,
    ) -> None:
        """Initialize with rate limit information."""
        super().__init__(message, engine_name, 429, cause)
        self.retry_after = retry_after


class FileOperationError(SubtitleTranslatorError):
    """Raised when file operations fail."""

    def __init__(
        self,
        message: str,
        file_path: str | None = None,
        cause: Exception | None = None,
    ) -> None:
        """Initialize with file path information."""
        super().__init__(message, cause)
        self.file_path = file_path


class ParseError(FileOperationError):
    """Raised when subtitle file parsing fails."""

    pass


class ValidationError(SubtitleTranslatorError):
    """Raised when input validation fails."""

    def __init__(
        self,
        message: str,
        field: str | None = None,
        cause: Exception | None = None,
    ) -> None:
        """Initialize with field information."""
        super().__init__(message, cause)
        self.field = field


class UserCancelledError(SubtitleTranslatorError):
    """Raised when user cancels an operation."""

    pass
