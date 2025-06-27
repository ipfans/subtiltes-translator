"""Google Gemini translation engine implementation."""

from __future__ import annotations

import logging
import pathlib
import tempfile
from typing import final

import google.generativeai as genai
import srt
from google.generativeai.types import (
    GenerationConfigDict,
    HarmBlockThreshold,
    HarmCategory,
)

from ..core.exceptions import (
    APIError,
    EngineConfigurationError,
    EngineNotAvailableError,
    ParseError,
)
from ..core.protocols import ConfigurationService, FileService
from ..core.types import SubtitleEntry, TranslationRequest
from ..services.file_service import ASSSubtitleEntry, SRTSubtitleEntry
from .base import BaseTranslationEngine


@final
class GeminiTranslationEngine(BaseTranslationEngine):
    """Google Gemini translation engine implementation."""

    def __init__(
        self,
        config_service: ConfigurationService,
        file_service: FileService,
        logger: logging.Logger | None = None,
    ) -> None:
        """Initialize Gemini translation engine."""
        super().__init__(config_service, file_service, logger)
        self._model: genai.GenerativeModel | None = None

    @property
    def name(self) -> str:
        """Human-readable name of the translation engine."""
        return "Google Gemini"

    @property
    def engine_key(self) -> str:
        """Configuration key for this engine."""
        return "gemini"

    def validate_configuration(self) -> None:
        """Validate Gemini engine configuration."""
        api_key = self.config_service.get_api_key(self.engine_key)

        if not api_key:
            raise EngineNotAvailableError(
                "Gemini API key 未配置",
                engine_name=self.name,
            )

        try:
            # Test API key by configuring genai
            genai.configure(api_key=api_key)
            self.logger.debug("Gemini API key validation passed")
        except Exception as e:
            raise EngineConfigurationError(
                f"Gemini API key 配置错误: {str(e)}",
                engine_name=self.name,
                cause=e,
            ) from e

    def _get_chunk_size(self) -> int:
        """Get chunk size for Gemini processing."""
        return 100  # Gemini can handle larger chunks

    def _translate_chunk_impl(
        self,
        subtitle_entries: list[SubtitleEntry],
        request: TranslationRequest,
    ) -> list[SubtitleEntry]:
        """Translate a chunk using Google Gemini."""
        if not subtitle_entries:
            return []

        try:
            # Initialize model if needed
            if self._model is None:
                self._model = self._create_model()

            # Convert entries to SRT format for processing
            srt_entries = self._convert_to_srt_entries(subtitle_entries)
            srt_content = srt.compose(srt_entries)

            # Create cache file for this chunk
            cache_file = self._get_cache_file_path(srt_content)

            # Check cache first
            if cache_file.exists():
                self.logger.debug(f"Using cached translation: {cache_file}")
                return self._load_from_cache(cache_file, subtitle_entries)

            # Upload content to Gemini
            uploaded_file = genai.upload_file(
                path=self._write_temp_file(srt_content),
                display_name="SRT subtitles",
                mime_type="text/plain",
            )

            try:
                # Prepare prompt and contents
                prompt = request.prompt or self.config_service.get_prompt()
                full_prompt = self._build_translation_prompt(
                    prompt,
                    request.source_language.value,
                    request.target_language.value,
                )

                contents = [full_prompt, uploaded_file]

                # Generate translation
                response = self._model.generate_content(
                    contents,
                    generation_config=self._get_generation_config(),
                )

                # Process response
                translated_content = self._extract_content_from_response(response.text)

                # Save to cache
                self._save_to_cache(cache_file, translated_content)

                # Parse translated content and map back to original format
                return self._parse_translated_content(translated_content, subtitle_entries)

            finally:
                # Clean up uploaded file
                try:
                    uploaded_file.delete()
                except Exception as e:
                    self.logger.warning(f"Failed to delete uploaded file: {e}")

        except Exception as e:
            self.logger.error(f"Gemini translation failed: {e}")
            raise APIError(
                f"Gemini 翻译失败: {str(e)}",
                engine_name=self.name,
                cause=e,
            ) from e

    def _create_model(self) -> genai.GenerativeModel:
        """Create and configure Gemini model."""
        api_key = self.config_service.get_api_key(self.engine_key)
        genai.configure(api_key=api_key)

        return genai.GenerativeModel(
            model_name="gemini-2.0-flash-exp",
            generation_config=self._get_generation_config(),
            safety_settings={
                HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
                HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
                HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
                HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
            },
        )

    def _get_generation_config(self) -> GenerationConfigDict:
        """Get generation configuration for Gemini."""
        return {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 64,
            "max_output_tokens": 65536,
            "response_mime_type": "text/plain",
        }  # type: ignore[misc]

    def _convert_to_srt_entries(self, entries: list[SubtitleEntry]) -> list[srt.Subtitle]:
        """Convert subtitle entries to SRT format for translation."""
        srt_entries: list[srt.Subtitle] = []

        for entry in entries:
            if isinstance(entry, SRTSubtitleEntry):
                srt_entries.append(entry.original_entry)
            elif isinstance(entry, ASSSubtitleEntry):
                # Convert ASS to SRT for translation
                srt_entry = srt.Subtitle(
                    index=entry.index,
                    start=entry.start,  # type: ignore[arg-type]
                    end=entry.end,  # type: ignore[arg-type]
                    content=entry.to_srt_format(),  # Use ASS-specific conversion
                )
                srt_entries.append(srt_entry)
            else:
                # Create new SRT entry from generic SubtitleEntry
                srt_entry = srt.Subtitle(
                    index=entry.index,
                    start=entry.start,  # type: ignore[arg-type]
                    end=entry.end,  # type: ignore[arg-type]
                    content=entry.content,
                )
                srt_entries.append(srt_entry)

        return srt_entries

    def _build_translation_prompt(
        self,
        base_prompt: str,
        source_lang: str,
        target_lang: str,
    ) -> str:
        """Build complete translation prompt."""
        return f"{base_prompt}\n\n请将以下{source_lang}字幕翻译成{target_lang}，保持原有的 SRT 格式和时间轴不变："

    def _write_temp_file(self, content: str) -> str:
        """Write content to temporary file and return path."""
        if not self._temp_dir:
            self._temp_dir = pathlib.Path(tempfile.mkdtemp(prefix="gemini_"))

        temp_file = self._temp_dir / f"chunk_{hash(content) % 10000}.srt"
        with temp_file.open("w", encoding="utf-8") as f:
            f.write(content)

        return str(temp_file)

    def _get_cache_file_path(self, content: str) -> pathlib.Path:
        """Get cache file path for content."""
        if not self._temp_dir:
            self._temp_dir = pathlib.Path(tempfile.mkdtemp(prefix="gemini_"))

        content_hash = hash(content) % 100000
        return self._temp_dir / f"cache_{content_hash}.srt"

    def _load_from_cache(
        self,
        cache_file: pathlib.Path,
        original_entries: list[SubtitleEntry],
    ) -> list[SubtitleEntry]:
        """Load translated content from cache."""
        try:
            with cache_file.open("r", encoding="utf-8") as f:
                content = f.read()

            return self._parse_translated_content(content, original_entries)

        except Exception as e:
            self.logger.warning(f"Failed to load from cache {cache_file}: {e}")
            # Remove corrupted cache file
            try:
                cache_file.unlink()
            except Exception:
                pass
            raise

    def _save_to_cache(self, cache_file: pathlib.Path, content: str) -> None:
        """Save translated content to cache."""
        try:
            with cache_file.open("w", encoding="utf-8") as f:
                f.write(content)
            self.logger.debug(f"Saved translation to cache: {cache_file}")
        except Exception as e:
            self.logger.warning(f"Failed to save to cache {cache_file}: {e}")

    def _extract_content_from_response(self, response_text: str) -> str:
        """Extract SRT content from Gemini response."""
        # Handle code blocks in response
        if "```" in response_text:
            # Find the content between triple backticks
            parts = response_text.split("```")
            if len(parts) >= 3:
                # Take the content from the first code block
                content = parts[1]
                # Remove language identifier if present
                lines = content.strip().split("\n")
                if lines and not lines[0].strip().isdigit():
                    lines = lines[1:]
                return "\n".join(lines)

        return response_text.strip()

    def _parse_translated_content(
        self,
        content: str,
        original_entries: list[SubtitleEntry],
    ) -> list[SubtitleEntry]:
        """Parse translated SRT content and map back to original entry types."""
        try:
            translated_srt_entries = list(srt.parse(content))

            if len(translated_srt_entries) != len(original_entries):
                self.logger.warning(
                    f"Translation count mismatch: {len(translated_srt_entries)} vs {len(original_entries)}"
                )

            result_entries: list[SubtitleEntry] = []

            for i, original_entry in enumerate(original_entries):
                if i < len(translated_srt_entries):
                    translated_srt = translated_srt_entries[i]
                    translated_text = translated_srt.content

                    if isinstance(original_entry, ASSSubtitleEntry):
                        # Create new ASS entry with translated text
                        new_ass_entry = ASSSubtitleEntry(
                            original_entry.original_dialogue,
                            original_entry.index,
                        )
                        new_ass_entry.apply_translated_text(translated_text)
                        result_entries.append(new_ass_entry)
                    else:
                        # Use SRT entry for SRT or generic entries
                        result_entries.append(SRTSubtitleEntry(translated_srt))
                else:
                    # If we have fewer translations than originals, keep original
                    result_entries.append(original_entry)

            return result_entries

        except Exception as e:
            self.logger.error(f"Failed to parse translated content: {e}")
            raise ParseError(f"翻译结果解析失败: {str(e)}") from e
