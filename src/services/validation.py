"""Validation service for input validation and business rules."""

from __future__ import annotations

import pathlib
import re
from typing import final

from ..core.types import TranslationRequest


@final
class ValidationService:
    """Service for validating user inputs and business rules."""

    def validate_translation_request(self, request: TranslationRequest) -> list[str]:
        """Validate translation request and return list of error messages."""
        errors: list[str] = []

        # Validate engine selection
        if not request.engine:
            errors.append("请先选择翻译引擎")

        # Validate subtitle file
        if not self._validate_subtitle_file(request.subtitle_file):
            errors.append("请选择有效的字幕文件")

        # Validate output directory
        if not self._validate_output_directory(request.output_directory):
            errors.append("请选择有效的输出目录")

        # Validate source language
        if not request.source_language:
            errors.append("请选择源语言")

        # Validate target language
        if not request.target_language:
            errors.append("请选择目标语言")

        # Validate that source and target languages are different
        if request.source_language and request.target_language and request.source_language == request.target_language:
            errors.append("源语言和目标语言不能相同")

        # Validate prompt if provided
        if request.prompt and not self._validate_prompt(request.prompt):
            errors.append("翻译提示词格式无效")

        return errors

    def validate_file_path(self, file_path: pathlib.Path) -> bool:
        """Validate file path exists and is accessible."""
        try:
            return file_path.exists() and file_path.is_file()
        except (OSError, PermissionError):
            return False

    def validate_api_key(self, api_key: str) -> bool:
        """Validate API key format."""
        if not api_key or not isinstance(api_key, str):
            return False

        # Basic validation - API key should be non-empty and reasonable length
        api_key = api_key.strip()
        if len(api_key) < 10 or len(api_key) > 500:
            return False

        # Check for basic format patterns
        # Most API keys are alphanumeric with some special characters
        if not re.match(r"^[a-zA-Z0-9._-]+$", api_key):
            return False

        return True

    def _validate_subtitle_file(self, file_path: pathlib.Path) -> bool:
        """Validate subtitle file exists and has correct extension."""
        if not self.validate_file_path(file_path):
            return False

        # Check file extension
        valid_extensions = {".srt", ".ass"}
        return file_path.suffix.lower() in valid_extensions

    def _validate_output_directory(self, directory_path: pathlib.Path) -> bool:
        """Validate output directory exists and is writable."""
        try:
            if not directory_path.exists():
                return False

            if not directory_path.is_dir():
                return False

            # Test if directory is writable by trying to create a temporary file
            test_file = directory_path / ".subtitle_translator_write_test"
            try:
                test_file.write_text("test")
                test_file.unlink()
                return True
            except (OSError, PermissionError):
                return False

        except (OSError, PermissionError):
            return False

    def _validate_prompt(self, prompt: str) -> bool:
        """Validate translation prompt."""
        if not prompt or not isinstance(prompt, str):
            return False

        prompt = prompt.strip()

        # Prompt should not be empty and should have reasonable length
        if len(prompt) < 10 or len(prompt) > 5000:
            return False

        # Check for obvious malicious content (basic filtering)
        suspicious_patterns = [
            r"<script.*?>",
            r"javascript:",
            r"on\w+\s*=",
            r"eval\s*\(",
        ]

        for pattern in suspicious_patterns:
            if re.search(pattern, prompt, re.IGNORECASE):
                return False

        return True
