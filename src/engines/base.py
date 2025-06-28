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
        progress_callback: ProgressCallback | None = None,
    ) -> list[SubtitleEntry]:
        """Translate a chunk of subtitle entries with error handling and validation."""
        if not subtitle_entries:
            return []

        try:
            self.validate_configuration()
            self.logger.info(
                f"Translating chunk of {len(subtitle_entries)} entries "
                f"from {request.source_language.value} to {request.target_language.value}"
            )

            # Attempt translation with retry mechanism
            result = self._translate_with_retry(subtitle_entries, request, progress_callback=progress_callback)

            # Validate and preserve timeline
            if progress_callback:
                progress_callback(0.9, "验证并保护时间轴...")
            validated_result = self._validate_and_preserve_timeline(result, subtitle_entries)

            self.logger.info(f"Successfully translated and validated {len(validated_result)} entries")
            return validated_result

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
        self.logger.info(f"Starting translation of {request.input_file}")

        try:
            # Create temporary directory for processing
            self._temp_dir = pathlib.Path(tempfile.mkdtemp(prefix=f"{self.engine_key}_"))

            # Determine file type and split into chunks
            file_type = self.file_service.get_file_type(request.input_file)
            chunk_files = self.file_service.split_subtitle_file(
                request.input_file,
                chunk_size=self._get_chunk_size(),
            )

            total_chunks = len(chunk_files)
            translated_entries: list[SubtitleEntry] = []

            # Process each chunk
            for i, chunk_file in enumerate(chunk_files, 1):
                self.logger.debug(f"Processing chunk {i}/{total_chunks}")

                # Report progress
                if progress_callback:
                    progress_value = 0.1 + (i - 1) / total_chunks * 0.8
                    progress_callback(progress_value, f"正在翻译第 {i} 个分片...")

                # Parse and translate chunk
                chunk_entries = self.file_service.parse_subtitle_file(chunk_file)

                # Create sub-progress callback for this chunk
                def chunk_progress_callback(chunk_progress: float, chunk_message: str) -> None:
                    if progress_callback:
                        # Calculate overall progress within this chunk's allocation
                        base_progress = 0.1 + (i - 1) / total_chunks * 0.8
                        chunk_allocation = 0.8 / total_chunks
                        overall_progress = base_progress + chunk_progress * chunk_allocation
                        progress_callback(overall_progress, f"分片 {i}: {chunk_message}")

                translated_chunk = self.translate_chunk(chunk_entries, request, chunk_progress_callback)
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
                progress_callback(1.0, "翻译完成")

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
        stem = request.input_file.stem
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

    def _translate_with_retry(
        self,
        subtitle_entries: list[SubtitleEntry],
        request: TranslationRequest,
        max_retries: int = 3,
        progress_callback: ProgressCallback | None = None,
    ) -> list[SubtitleEntry]:
        """Translate with retry mechanism for count validation."""
        last_exception = None

        for attempt in range(max_retries):
            try:
                self.logger.debug(f"Translation attempt {attempt + 1}/{max_retries}")

                # Update progress for retry attempts
                if progress_callback and attempt > 0:
                    progress_callback(
                        0.5,  # Maintain current progress level
                        f"翻译重试中... (尝试 {attempt + 1}/{max_retries})",
                    )

                result = self._translate_chunk_impl(subtitle_entries, request)

                # Validate translation count
                if len(result) != len(subtitle_entries):
                    error_msg = (
                        f"翻译数量不匹配: 期望 {len(subtitle_entries)} 条，"
                        f"实际得到 {len(result)} 条 (尝试 {attempt + 1}/{max_retries})"
                    )
                    self.logger.warning(error_msg)

                    if attempt < max_retries - 1:
                        continue  # Retry
                    else:
                        # Last attempt failed, try to fix the result
                        if progress_callback:
                            progress_callback(0.7, "修复翻译数量不匹配...")
                        result = self._fix_count_mismatch(result, subtitle_entries)

                return result

            except Exception as e:
                last_exception = e
                self.logger.warning(f"Translation attempt {attempt + 1} failed: {e}")
                if attempt == max_retries - 1:
                    raise e

        raise last_exception or TranslationEngineError(
            "所有翻译尝试都失败了",
            engine_name=self.name,
        )

    def _validate_and_preserve_timeline(
        self,
        translated_entries: list[SubtitleEntry],
        original_entries: list[SubtitleEntry],
    ) -> list[SubtitleEntry]:
        """Validate translation results and ensure timeline preservation."""
        if len(translated_entries) != len(original_entries):
            self.logger.warning(f"最终翻译数量仍不匹配: {len(translated_entries)} vs {len(original_entries)}")

        # Ensure timeline preservation by mapping translated content to original timing
        preserved_entries: list[SubtitleEntry] = []

        for i, original_entry in enumerate(original_entries):
            if i < len(translated_entries):
                translated_entry = translated_entries[i]
                # Create new entry with original timing but translated content
                preserved_entry = self._create_timeline_preserved_entry(original_entry, translated_entry.content)
                preserved_entries.append(preserved_entry)
            else:
                # If we have fewer translations, keep original entry
                self.logger.warning(f"缺少翻译，保留原文: 条目 {i + 1}")
                preserved_entries.append(original_entry)

        return preserved_entries

    def _create_timeline_preserved_entry(
        self,
        original_entry: SubtitleEntry,
        translated_content: str,
    ) -> SubtitleEntry:
        """Create a new entry preserving original timeline with translated content."""
        from ..services.file_service import ASSSubtitleEntry, SRTSubtitleEntry
        import srt

        if isinstance(original_entry, ASSSubtitleEntry):
            # For ASS entries, preserve all formatting
            original_document = getattr(original_entry, "_original_document", None)
            new_entry = ASSSubtitleEntry(
                original_entry.original_dialogue,
                original_entry.index,
                original_document,
            )
            new_entry.apply_translated_text(translated_content)
            return new_entry
        elif isinstance(original_entry, SRTSubtitleEntry):
            # For SRT entries, create new SRT with original timing
            new_srt = srt.Subtitle(
                index=original_entry.index,
                start=original_entry.start,
                end=original_entry.end,
                content=translated_content,
            )
            return SRTSubtitleEntry(new_srt)
        else:
            # For generic entries, try to preserve what we can
            # This is a fallback - specific implementations should handle this better
            new_srt = srt.Subtitle(
                index=original_entry.index,
                start=original_entry.start,
                end=original_entry.end,
                content=translated_content,
            )
            return SRTSubtitleEntry(new_srt)

    def _fix_count_mismatch(
        self,
        translated_entries: list[SubtitleEntry],
        original_entries: list[SubtitleEntry],
    ) -> list[SubtitleEntry]:
        """Attempt to fix count mismatch by padding or truncating."""
        original_count = len(original_entries)
        translated_count = len(translated_entries)

        if translated_count < original_count:
            # Pad with original entries
            self.logger.info(f"补充缺失的 {original_count - translated_count} 个条目")
            result = list(translated_entries)
            for i in range(translated_count, original_count):
                result.append(original_entries[i])
            return result
        elif translated_count > original_count:
            # Truncate excess entries
            self.logger.info(f"截断多余的 {translated_count - original_count} 个条目")
            return translated_entries[:original_count]

        return translated_entries

    def __del__(self) -> None:
        """Ensure cleanup on object destruction."""
        self._cleanup_temp_dir()
