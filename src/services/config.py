"""Enhanced configuration service with caching and validation."""

from __future__ import annotations

import json
import logging
import os
import pathlib
from typing import final

from ..core.exceptions import ConfigurationError
from ..core.types import ConfigDict


@final
class ConfigurationService:
    """Enhanced configuration service with caching and validation."""

    DEFAULT_CONFIG: ConfigDict = {
        "openai_key": "",
        "openai_base_url": "https://api.openai.com/v1",
        "openai_model": "gpt-4o-mini",
        "claude_key": "",
        "gemini_key": "",
        "prompt": (
            "你正在尝试进行翻译一个美国电视剧剧集的英语 SRT 字幕，翻译成中文。"
            "影片是1965年的 Get Smart，影片包含谍战内容，日常生活，其他的一些美式俚语等内容。"
            "音频采用转录生成，你需要根据前后文修正转录错误的内容，并进行翻译。"
            "翻译要求根据上下文修正成中文母语者熟悉的表达方式，需要你保持原有文件格式进行输出，"
            "并对输出内容中的中文进行润色，润色时需要根据前后相关内容矫正名词。"
            "无需进行说明，保证原意不变，不生成任何 SRT 文件中不存在的内容"
        ),
    }

    def __init__(
        self,
        config_file: pathlib.Path | str = "config.json",
        logger: logging.Logger | None = None,
    ) -> None:
        """Initialize configuration service."""
        self.config_file = pathlib.Path(config_file)
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self._config_cache: ConfigDict | None = None
        self._file_mtime: float | None = None

    def load_config(self) -> ConfigDict:
        """Load configuration with caching and file modification detection."""
        try:
            # Check if we need to reload from file
            if self._should_reload_config():
                self._load_from_file()

            # Return cached config or default
            return self._config_cache or self.DEFAULT_CONFIG.copy()

        except Exception as e:
            self.logger.error(f"Failed to load configuration: {e}")
            raise ConfigurationError(f"配置加载失败: {str(e)}") from e

    def save_config(self, config: ConfigDict) -> None:
        """Save configuration to file with validation."""
        try:
            self._validate_config(config)

            # Ensure parent directory exists
            self.config_file.parent.mkdir(parents=True, exist_ok=True)

            # Write to temporary file first for atomic operation
            temp_file = self.config_file.with_suffix(".tmp")
            with temp_file.open("w", encoding="utf-8") as f:
                json.dump(config, f, indent=2, ensure_ascii=False)

            # Atomic rename
            temp_file.replace(self.config_file)

            # Update cache and mtime
            self._config_cache = config.copy()
            self._file_mtime = self.config_file.stat().st_mtime

            self.logger.info("Configuration saved successfully")

        except Exception as e:
            self.logger.error(f"Failed to save configuration: {e}")
            raise ConfigurationError(f"配置保存失败: {str(e)}") from e

    def get_api_key(self, engine: str) -> str:
        """Get API key for specified engine."""
        config = self.load_config()
        key_name = f"{engine.lower()}_key"

        # Check environment variable first
        env_key = f"SUBTITLE_TRANSLATOR_{engine.upper()}_KEY"
        env_value = os.getenv(env_key)
        if env_value:
            return env_value

        # Return from config
        return config.get(key_name, "")  # type: ignore[misc]

    def set_api_key(self, engine: str, key: str) -> None:
        """Set API key for specified engine."""
        config = self.load_config()
        key_name = f"{engine.lower()}_key"
        config[key_name] = key  # type: ignore[misc]
        self.save_config(config)

    def get_prompt(self) -> str:
        """Get current translation prompt."""
        config = self.load_config()
        return config.get("prompt", self.DEFAULT_CONFIG["prompt"])

    def set_prompt(self, prompt: str) -> None:
        """Set translation prompt."""
        config = self.load_config()
        config["prompt"] = prompt
        self.save_config(config)

    def get_openai_config(self) -> dict[str, str]:
        """Get OpenAI-specific configuration."""
        config = self.load_config()
        return {
            "api_key": self.get_api_key("openai"),
            "base_url": config.get("openai_base_url", self.DEFAULT_CONFIG["openai_base_url"]),
            "model": config.get("openai_model", self.DEFAULT_CONFIG["openai_model"]),
        }

    def set_openai_config(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        """Set OpenAI configuration."""
        config = self.load_config()

        if api_key is not None:
            config["openai_key"] = api_key
        if base_url is not None:
            config["openai_base_url"] = base_url
        if model is not None:
            config["openai_model"] = model

        self.save_config(config)

    def _should_reload_config(self) -> bool:
        """Check if configuration should be reloaded from file."""
        if not self.config_file.exists():
            return self._config_cache is None

        if self._config_cache is None:
            return True

        current_mtime = self.config_file.stat().st_mtime
        return current_mtime != self._file_mtime

    def _load_from_file(self) -> None:
        """Load configuration from file."""
        if not self.config_file.exists():
            self.logger.info("Configuration file not found, using defaults")
            self._config_cache = self.DEFAULT_CONFIG.copy()
            self._file_mtime = None
            return

        try:
            with self.config_file.open("r", encoding="utf-8") as f:
                loaded_config = json.load(f)

            # Merge with defaults to ensure all keys exist
            config = self.DEFAULT_CONFIG.copy()
            config.update(loaded_config)

            self._validate_config(config)
            self._config_cache = config
            self._file_mtime = self.config_file.stat().st_mtime

            self.logger.debug("Configuration loaded from file")

        except json.JSONDecodeError as e:
            raise ConfigurationError(f"配置文件格式错误: {str(e)}") from e
        except Exception as e:
            raise ConfigurationError(f"无法读取配置文件: {str(e)}") from e

    def _validate_config(self, config: ConfigDict) -> None:
        """Validate configuration structure and values."""
        # Check required keys
        required_keys = set(self.DEFAULT_CONFIG.keys())
        config_keys = set(config.keys())

        missing_keys = required_keys - config_keys
        if missing_keys:
            raise ConfigurationError(f"配置缺少必需键: {missing_keys}")

        # Validate types
        for key, default_value in self.DEFAULT_CONFIG.items():
            if key in config and not isinstance(config[key], type(default_value)):
                raise ConfigurationError(
                    f"配置键 '{key}' 类型错误: 期望 {type(default_value).__name__}, 实际 {type(config[key]).__name__}"
                )

        # Validate URL format for base_url
        if "openai_base_url" in config:
            base_url = config["openai_base_url"]
            if (
                base_url
                and isinstance(base_url, str)
                and not (base_url.startswith("http://") or base_url.startswith("https://"))
            ):
                raise ConfigurationError(f"无效的 OpenAI base URL: {base_url}")

    def clear_cache(self) -> None:
        """Clear configuration cache to force reload."""
        self._config_cache = None
        self._file_mtime = None
        self.logger.debug("Configuration cache cleared")
