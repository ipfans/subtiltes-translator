"""Abstract base class for translation engines."""

from __future__ import annotations

import logging
import pathlib
import tempfile
from abc import ABC, abstractmethod
from typing import final

from ..core.exceptions import (
    EngineConfigurationError,
    EngineNotAvailableError,
    TranslationEngineError,
)
from ..core.protocols import ConfigurationService, FileService
from ..core.types import (
    FileType,
    ProgressCallback,
    SubtitleEntry,
    TranslationProgress,
    TranslationRequest,
)


class BaseTranslationEngine(ABC):
    """Abstract base class for translation engines implementing common functionality."""

    def __init__(
        self,
        config_service: ConfigurationService,
        file_service: FileService,
        logger: logging.Logger | None = None,
    ) -> None:
        """Initialize the translation engine with dependencies."""
        self.config_service = config_service
        self.file_service = file_service
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self._temp_dir: pathlib.Path | None = None

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable name of the translation engine."""
        ...

    @property
    @abstractmethod
    def engine_key(self) -> str:
        """Configuration key for this engine (e.g., 'gemini', 'openai')."""
        ...

    @property
    def is_available(self) -> bool:
        """Check if the engine is properly configured and available."""
        try:
            self.validate_configuration()
            return True
        except (EngineConfigurationError, EngineNotAvailableError):
            return False

    @abstractmethod
    def validate_configuration(self) -> None:
        """Validate engine configuration. Raises exception if invalid."""
        ...

    @abstractmethod
    def _translate_chunk_impl(
        self,
        subtitle_entries: list[SubtitleEntry],
        request: TranslationRequest,
    ) -> list[SubtitleEntry]:
        """Engine-specific implementation of chunk translation."""
        ...

    @final
    def translate_chunk(
        self,
        subtitle_entries: list[SubtitleEntry],
        request: TranslationRequest,
    ) -> list[SubtitleEntry]:
        """Translate a chunk of subtitle entries with error handling."""
        if not subtitle_entries:
            return []

        try:
            self.validate_configuration()
            self.logger.info(
                f"Translating chunk of {len(subtitle_entries)} entries "
                f"from {request.source_language.value} to {request.target_language.value}"
            )

            result = self._translate_chunk_impl(subtitle_entries, request)

            self.logger.info(f"Successfully translated {len(result)} entries")
            return result

        except Exception as e:
            self.logger.error(f"Translation failed: {e}")
            raise TranslationEngineError(
                f"翻译失败: {str(e)}",
                engine_name=self.name,
                cause=e,
            ) from e

    @final
    def translate_subtitle_file(
        self,
        request: TranslationRequest,
        progress_callback: ProgressCallback | None = None,
    ) -> pathlib.Path:
        """Translate an entire subtitle file with progress tracking."""
        self.logger.info(f"Starting translation of {request.subtitle_file}")

        try:
            # Create temporary directory for processing
            self._temp_dir = pathlib.Path(tempfile.mkdtemp(prefix=f"{self.engine_key}_"))

            # Determine file type and split into chunks
            file_type = self.file_service.get_file_type(request.subtitle_file)
            chunk_files = self.file_service.split_subtitle_file(
                request.subtitle_file,
                chunk_size=self._get_chunk_size(),
            )

            total_chunks = len(chunk_files)
            translated_entries: list[SubtitleEntry] = []

            # Process each chunk
            for i, chunk_file in enumerate(chunk_files, 1):
                self.logger.debug(f"Processing chunk {i}/{total_chunks}")

                # Report progress
                if progress_callback:
                    progress = TranslationProgress(
                        current_chunk=i - 1,
                        total_chunks=total_chunks,
                        current_file=str(chunk_file),
                        status_message=f"正在翻译第 {i} 个分片...",
                    )
                    progress_callback(progress)

                # Parse and translate chunk
                chunk_entries = self.file_service.parse_subtitle_file(chunk_file)
                translated_chunk = self.translate_chunk(chunk_entries, request)
                translated_entries.extend(translated_chunk)

            # Generate output file path
            output_path = self._generate_output_path(request, file_type)

            # Write translated content
            self.file_service.write_subtitle_file(
                translated_entries,
                output_path,
                file_type,
            )

            # Report completion
            if progress_callback:
                progress = TranslationProgress(
                    current_chunk=total_chunks,
                    total_chunks=total_chunks,
                    status_message="翻译完成",
                )
                progress_callback(progress)

            self.logger.info(f"Translation completed: {output_path}")
            return output_path

        except Exception as e:
            self.logger.error(f"Translation failed: {e}")
            raise TranslationEngineError(
                f"翻译文件失败: {str(e)}",
                engine_name=self.name,
                cause=e,
            ) from e

        finally:
            # Cleanup temporary directory
            self._cleanup_temp_dir()

    def _get_chunk_size(self) -> int:
        """Get the chunk size for splitting subtitle files."""
        return 100  # Can be overridden by subclasses

    def _generate_output_path(
        self,
        request: TranslationRequest,
        file_type: FileType,
    ) -> pathlib.Path:
        """Generate output file path based on request and file type."""
        stem = request.subtitle_file.stem
        suffix = f"_{request.target_language.value}"
        extension = f".{file_type.value}"

        output_filename = f"{stem}{suffix}{extension}"
        return request.output_directory / output_filename

    def _cleanup_temp_dir(self) -> None:
        """Clean up temporary directory and files."""
        if self._temp_dir and self._temp_dir.exists():
            try:
                import shutil

                shutil.rmtree(self._temp_dir)
                self.logger.debug(f"Cleaned up temporary directory: {self._temp_dir}")
            except Exception as e:
                self.logger.warning(f"Failed to cleanup temp directory: {e}")
            finally:
                self._temp_dir = None

    def __del__(self) -> None:
        """Ensure cleanup on object destruction."""
        self._cleanup_temp_dir()
