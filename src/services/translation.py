"""Translation service coordinator implementing dependency injection and engine management."""

from __future__ import annotations

import logging
import pathlib
from typing import final

from ..core.exceptions import (
    EngineNotAvailableError,
    TranslationEngineError,
    ValidationError,
)
from ..core.protocols import (
    ConfigurationService,
    FileService,
    NotificationService,
    TranslationEngine,
    ValidationService,
)
from .context_analyzer import ContextAnalyzer
from ..core.types import ProgressCallback, TranslationRequest
from ..engines.gemini import GeminiTranslationEngine
from ..engines.openai import OpenAITranslationEngine


@final
class TranslationServiceCoordinator:
    """Coordinates translation operations with proper dependency injection."""

    def __init__(
        self,
        config_service: ConfigurationService,
        file_service: FileService,
        notification_service: NotificationService,
        validation_service: ValidationService,
        logger: logging.Logger | None = None,
    ) -> None:
        """Initialize translation service with dependencies."""
        self.config_service = config_service
        self.file_service = file_service
        self.notification_service = notification_service
        self.validation_service = validation_service
        self.logger = logger or logging.getLogger(self.__class__.__name__)

        # Initialize context analyzer
        self.context_analyzer = ContextAnalyzer(file_service, logger)

        # Registry of available engines
        self._engines: dict[str, TranslationEngine] = {}
        self._initialize_engines()

    def register_engine(self, engine: TranslationEngine) -> None:
        """Register a translation engine."""
        self._engines[engine.name] = engine
        self.logger.info(f"Registered translation engine: {engine.name}")

    def get_available_engines(self) -> list[str]:
        """Get list of available engine names."""
        available = []
        for name, engine in self._engines.items():
            if engine.is_available:
                available.append(name)

        self.logger.debug(f"Available engines: {available}")
        return available

    def get_engine(self, engine_name: str) -> TranslationEngine:
        """Get translation engine by name."""
        if engine_name not in self._engines:
            raise EngineNotAvailableError(
                f"翻译引擎不存在: {engine_name}",
                engine_name=engine_name,
            )

        engine = self._engines[engine_name]
        if not engine.is_available:
            raise EngineNotAvailableError(
                f"翻译引擎未配置或不可用: {engine_name}",
                engine_name=engine_name,
            )

        return engine

    def translate(
        self,
        request: TranslationRequest,
        progress_callback: ProgressCallback | None = None,
    ) -> pathlib.Path:
        """Execute translation using appropriate engine."""
        try:
            # Validate request
            self.logger.info(f"Starting translation with {request.engine.value}")
            validation_errors = self.validation_service.validate_translation_request(request)

            if validation_errors:
                error_message = "; ".join(validation_errors)
                raise ValidationError(f"翻译请求验证失败: {error_message}")

            # Analyze subtitle content for story context
            if progress_callback:
                progress_callback(0.05, "分析字幕内容，提取故事背景...")

            story_context = ""
            try:
                story_context = self.context_analyzer.analyze_subtitle_file(request.input_file)
                self.logger.info(f"Generated story context: {len(story_context)} characters")
            except Exception as e:
                self.logger.warning(f"Failed to analyze story context: {e}")
                # Continue without context if analysis fails

            # Get and validate engine
            engine = self.get_engine(request.engine.value)

            # Create enhanced request with story context
            enhanced_request = self._enhance_request_with_context(request, story_context)

            # Execute translation
            if progress_callback:
                progress_callback(0.1, "开始翻译...")

            output_path = engine.translate_subtitle_file(enhanced_request, progress_callback)

            self.logger.info(f"Translation completed successfully: {output_path}")
            return output_path

        except ValidationError:
            # Re-raise validation errors without wrapping
            raise

        except Exception as e:
            self.logger.error(f"Translation failed: {e}")

            # Wrap in TranslationEngineError if not already wrapped
            if not isinstance(e, TranslationEngineError):
                raise TranslationEngineError(
                    f"翻译失败: {str(e)}",
                    engine_name=request.engine.value,
                    cause=e,
                ) from e
            else:
                raise

    def is_engine_available(self, engine_name: str) -> bool:
        """Check if an engine is available."""
        return engine_name in self._engines and self._engines[engine_name].is_available

    def get_default_engine(self) -> str | None:
        """Get the first available engine as default."""
        available = self.get_available_engines()
        return available[0] if available else None

    def refresh_engine_availability(self) -> None:
        """Refresh engine availability by re-checking configurations."""
        self.logger.debug("Refreshing engine availability")

        # Clear any cached configurations
        self.config_service.clear_cache()

        # Re-initialize engines to pick up configuration changes
        self._initialize_engines()

    def _initialize_engines(self) -> None:
        """Initialize all supported translation engines."""
        # Clear existing engines
        self._engines.clear()

        # Register Gemini engine
        try:
            gemini_engine = GeminiTranslationEngine(
                self.config_service,
                self.file_service,
                self.logger,
            )
            self.register_engine(gemini_engine)
        except Exception as e:
            self.logger.warning(f"Failed to initialize Gemini engine: {e}")

        # Register OpenAI engine
        try:
            openai_engine = OpenAITranslationEngine(
                self.config_service,
                self.file_service,
                self.logger,
            )
            self.register_engine(openai_engine)
        except Exception as e:
            self.logger.warning(f"Failed to initialize OpenAI engine: {e}")

        # claude_engine = ClaudeTranslationEngine(...)
        # self.register_engine(claude_engine)

        self.logger.info(f"Initialized {len(self._engines)} translation engines")

    def _enhance_request_with_context(
        self,
        request: TranslationRequest,
        story_context: str,
    ) -> TranslationRequest:
        """Enhance translation request with story context information."""
        if not story_context:
            return request

        # Create a new request with story context
        from dataclasses import replace

        enhanced_request = replace(request, story_context=story_context)

        self.logger.debug(f"Enhanced request with story context: {len(story_context)} characters")
        return enhanced_request
