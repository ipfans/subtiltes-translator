"""Type definitions and data structures for the subtitle translator."""

from __future__ import annotations

import pathlib
from dataclasses import dataclass
from enum import Enum
from typing import Protocol, TypedDict


class SupportedLanguage(Enum):
    """Supported subtitle languages with their display names."""

    ENGLISH = "英语"
    JAPANESE = "日语"
    KOREAN = "韩语"
    FRENCH = "法语"
    GERMAN = "德语"
    SPANISH = "西班牙语"
    CHINESE = "中文"


class TranslationEngine(Enum):
    """Supported translation engines."""

    OPENAI = "OpenAI"
    CLAUDE = "Claude"
    GEMINI = "Google Gemini"


class FileType(Enum):
    """Supported subtitle file formats."""

    SRT = "srt"
    ASS = "ass"


@dataclass(frozen=True)
class TranslationRequest:
    """Immutable data class for translation requests with proper validation."""

    engine: TranslationEngine
    input_file: pathlib.Path
    output_directory: pathlib.Path
    source_language: SupportedLanguage
    target_language: SupportedLanguage = SupportedLanguage.CHINESE
    prompt: str | None = None
    story_context: str | None = None

    def __post_init__(self) -> None:
        """Validate the translation request after initialization."""
        if not self.input_file.exists():
            raise ValueError(f"字幕文件不存在: {self.input_file}")

        if not self.output_directory.exists():
            raise ValueError(f"输出目录不存在: {self.output_directory}")

        if not self.output_directory.is_dir():
            raise ValueError(f"输出路径不是目录: {self.output_directory}")


@dataclass
class TranslationProgress:
    """Progress information for translation operations."""

    current_chunk: int
    total_chunks: int
    current_file: str | None = None
    status_message: str | None = None

    @property
    def percentage(self) -> float:
        """Calculate completion percentage."""
        if self.total_chunks == 0:
            return 0.0
        return (self.current_chunk / self.total_chunks) * 100.0

    @property
    def is_complete(self) -> bool:
        """Check if translation is complete."""
        return self.current_chunk >= self.total_chunks


class ConfigDict(TypedDict):
    """Type definition for configuration dictionary."""

    openai_key: str
    openai_base_url: str
    openai_model: str
    claude_key: str
    gemini_key: str
    prompt: str


class ProgressCallback(Protocol):
    """Protocol for progress callback functions."""

    def __call__(self, progress: float, message: str) -> None:
        """Called to report translation progress."""
        ...


class SubtitleEntry(Protocol):
    """Protocol for subtitle entries (SRT/ASS compatible)."""

    @property
    def index(self) -> int:
        """Entry index/number."""
        ...

    @property
    def start(self) -> object:
        """Start time of the subtitle."""
        ...

    @property
    def end(self) -> object:
        """End time of the subtitle."""
        ...

    @property
    def content(self) -> str:
        """Text content of the subtitle."""
        ...
