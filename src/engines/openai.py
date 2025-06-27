"""OpenAI-compatible translation engine implementation."""

from __future__ import annotations

import logging
import pathlib
import tempfile
from typing import final

import srt

from ..core.exceptions import (
    APIError,
    EngineConfigurationError,
    EngineNotAvailableError,
    ParseError,
    RateLimitError,
)
from ..core.protocols import ConfigurationService, FileService
from ..core.types import SubtitleEntry, TranslationRequest
from ..services.file_service import ASSSubtitleEntry, SRTSubtitleEntry
from .base import BaseTranslationEngine

try:
    import openai
    from openai import OpenAI

    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    OpenAI = None
    openai = None


@final
class OpenAITranslationEngine(BaseTranslationEngine):
    """OpenAI-compatible translation engine supporting multiple providers."""

    def __init__(
        self,
        config_service: ConfigurationService,
        file_service: FileService,
        logger: logging.Logger | None = None,
    ) -> None:
        """Initialize OpenAI translation engine."""
        super().__init__(config_service, file_service, logger)
        self._client: OpenAI | None = None

    @property
    def name(self) -> str:
        """Human-readable name of the translation engine."""
        return "OpenAI"

    @property
    def engine_key(self) -> str:
        """Configuration key for this engine."""
        return "openai"

    def validate_configuration(self) -> None:
        """Validate OpenAI engine configuration."""
        if not OPENAI_AVAILABLE:
            raise EngineNotAvailableError(
                "OpenAI 库未安装，请运行: pip install openai",
                engine_name=self.name,
            )

        openai_config = self.config_service.get_openai_config()
        api_key = openai_config["api_key"]
        base_url = openai_config["base_url"]
        model = openai_config["model"]

        if not api_key:
            raise EngineNotAvailableError(
                "OpenAI API key 未配置",
                engine_name=self.name,
            )

        if not base_url:
            raise EngineConfigurationError(
                "OpenAI base URL 未配置",
                engine_name=self.name,
            )

        if not model:
            raise EngineConfigurationError(
                "OpenAI model 未配置",
                engine_name=self.name,
            )

        # Validate URL format
        if not (base_url.startswith("http://") or base_url.startswith("https://")):
            raise EngineConfigurationError(
                f"无效的 OpenAI base URL: {base_url}",
                engine_name=self.name,
            )

        try:
            # Test client creation
            self._get_client()
            self.logger.debug("OpenAI configuration validation passed")
        except Exception as e:
            raise EngineConfigurationError(
                f"OpenAI 配置错误: {str(e)}",
                engine_name=self.name,
                cause=e,
            ) from e

    def _get_chunk_size(self) -> int:
        """Get chunk size for OpenAI processing."""
        return 50  # Smaller chunks for better API handling

    def _translate_chunk_impl(
        self,
        subtitle_entries: list[SubtitleEntry],
        request: TranslationRequest,
    ) -> list[SubtitleEntry]:
        """Translate a chunk using OpenAI API."""
        if not subtitle_entries:
            return []

        try:
            # Get OpenAI client
            client = self._get_client()

            # Convert entries to SRT format for processing
            srt_entries = self._convert_to_srt_entries(subtitle_entries)
            srt_content = self._format_srt_for_translation(srt_entries)

            # Create cache file for this chunk
            cache_file = self._get_cache_file_path(srt_content)

            # Check cache first
            if cache_file.exists():
                self.logger.debug(f"Using cached translation: {cache_file}")
                return self._load_from_cache(cache_file)

            # Prepare messages for OpenAI
            messages = self._build_messages(
                srt_content,
                request.source_language.value,
                request.target_language.value,
                request.prompt or self.config_service.get_prompt(),
            )

            # Call OpenAI API
            response = client.chat.completions.create(
                model=self.config_service.get_openai_config()["model"],
                messages=messages,
                temperature=0.7,
                max_tokens=4000,
                top_p=0.9,
                frequency_penalty=0.1,
                presence_penalty=0.1,
            )

            # Extract translated content
            translated_content = response.choices[0].message.content
            if not translated_content:
                raise APIError("OpenAI 返回空内容", engine_name=self.name)

            # Process and clean the response
            cleaned_content = self._extract_srt_from_response(translated_content)

            # Save to cache
            self._save_to_cache(cache_file, cleaned_content)

            # Parse translated content and map back to original format
            return self._parse_translated_content(cleaned_content, subtitle_entries)

        except openai.RateLimitError as e:
            self.logger.warning(f"OpenAI rate limit exceeded: {e}")
            raise RateLimitError(
                "OpenAI API 速率限制，请稍后重试",
                engine_name=self.name,
                retry_after=getattr(e, "retry_after", None),
                cause=e,
            ) from e

        except openai.AuthenticationError as e:
            self.logger.error(f"OpenAI authentication failed: {e}")
            raise EngineConfigurationError(
                "OpenAI API key 无效或已过期",
                engine_name=self.name,
                cause=e,
            ) from e

        except openai.BadRequestError as e:
            self.logger.error(f"OpenAI bad request: {e}")
            raise APIError(
                f"OpenAI API 请求错误: {str(e)}",
                engine_name=self.name,
                status_code=400,
                cause=e,
            ) from e

        except Exception as e:
            self.logger.error(f"OpenAI translation failed: {e}")
            raise APIError(
                f"OpenAI 翻译失败: {str(e)}",
                engine_name=self.name,
                cause=e,
            ) from e

    def _get_client(self) -> OpenAI:
        """Get or create OpenAI client."""
        if self._client is None:
            openai_config = self.config_service.get_openai_config()

            # Handle base URL formatting
            base_url = openai_config["base_url"]
            if not base_url.endswith("/"):
                base_url += "/"

            self._client = OpenAI(
                api_key=openai_config["api_key"],
                base_url=base_url,
                timeout=60.0,  # 60 seconds timeout
                max_retries=3,
            )

            self.logger.info(f"Created OpenAI client with base_url: {base_url}")

        return self._client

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

    def _format_srt_for_translation(self, srt_entries: list[srt.Subtitle]) -> str:
        """Format SRT entries for translation, keeping structure clear."""
        return srt.compose(srt_entries)

    def _build_messages(
        self,
        srt_content: str,
        source_lang: str,
        target_lang: str,
        base_prompt: str,
    ) -> list[dict[str, str]]:
        """Build messages for OpenAI chat completion."""
        system_prompt = (
            f"你是一个专业的字幕翻译专家。请将以下{source_lang}字幕翻译成{target_lang}。\n\n"
            f"要求：\n"
            f"1. 保持SRT字幕格式不变（序号、时间轴、空行）\n"
            f"2. 只翻译文本内容，不要修改时间轴\n"
            f"3. 翻译要自然流畅，符合{target_lang}表达习惯\n"
            f"4. 保持原文的语气和情感\n"
            f"5. 如果遇到专有名词或人名，保持一致性\n\n"
            f"额外指导：{base_prompt}"
        )

        user_prompt = (
            f"请翻译以下SRT格式的{source_lang}字幕到{target_lang}，保持格式完全一致：\n\n"
            f"{srt_content}\n\n"
            f"请确保输出是有效的SRT格式，直接给出翻译结果，不要添加任何解释。"
        )

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def _extract_srt_from_response(self, response_text: str) -> str:
        """Extract SRT content from OpenAI response."""
        # Remove any markdown code blocks
        content = response_text.strip()

        # Handle code blocks
        if "```" in content:
            # Find content between triple backticks
            parts = content.split("```")
            if len(parts) >= 3:
                # Take the content from the first code block
                content = parts[1]
                # Remove language identifier if present
                lines = content.strip().split("\n")
                if lines and not lines[0].strip().isdigit():
                    lines = lines[1:]
                content = "\n".join(lines)

        # Clean up common issues
        content = content.strip()

        # Ensure we have valid SRT structure
        if not content or not any(line.strip().isdigit() for line in content.split("\n")[:5]):
            raise ParseError("OpenAI 响应不包含有效的SRT格式内容")

        return content

    def _get_cache_file_path(self, content: str) -> pathlib.Path:
        """Get cache file path for content."""
        if not self._temp_dir:
            self._temp_dir = pathlib.Path(tempfile.mkdtemp(prefix="openai_"))

        content_hash = hash(content) % 100000
        return self._temp_dir / f"cache_{content_hash}.srt"

    def _load_from_cache(self, cache_file: pathlib.Path) -> list[SubtitleEntry]:
        """Load translated content from cache."""
        try:
            with cache_file.open("r", encoding="utf-8") as f:
                content = f.read()

            return self._parse_translated_content(content, [])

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

    def _parse_translated_content(
        self,
        content: str,
        original_entries: list[SubtitleEntry],
    ) -> list[SubtitleEntry]:
        """Parse translated SRT content and map back to original entry types."""
        try:
            translated_srt_entries = list(srt.parse(content))
            if not translated_srt_entries:
                raise ParseError("解析后的字幕条目为空")

            # If no original entries provided (cache case), return SRT entries
            if not original_entries:
                return [SRTSubtitleEntry(entry) for entry in translated_srt_entries]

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
            self.logger.debug(f"Content that failed to parse: {content[:500]}...")
            raise ParseError(f"翻译结果解析失败: {str(e)}") from e
