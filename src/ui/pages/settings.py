"""Settings page implementation with OpenAI configuration support."""

from __future__ import annotations

from typing import Callable, final

import flet as ft

from ...core.protocols import ConfigurationService, NotificationService
from ...ui.styles import UIStyleConfig


@final
class SettingsPage:
    """Settings page component with comprehensive API configuration."""

    def __init__(
        self,
        page: ft.Page,
        config_service: ConfigurationService,
        notification_service: NotificationService,
        on_return: Callable[[], None] | None = None,
        disable_back: bool = False,
    ) -> None:
        """Initialize settings page."""
        self.page = page
        self.config_service = config_service
        self.notification_service = notification_service
        self.on_return = on_return
        self.disable_back = disable_back

        # UI components
        self._ui_components: dict[str, ft.Control] = {}
        self._create_ui_components()

    def show(self) -> None:
        """Display the settings page."""
        self.page.clean()
        self.page.add(self._create_settings_layout())

    def _create_ui_components(self) -> None:
        """Create all UI components for settings."""
        config = self.config_service.load_config()
        openai_config = self.config_service.get_openai_config()

        # Title
        self._ui_components["title"] = ft.Text(
            "设置",
            style=ft.TextThemeStyle.HEADLINE_LARGE,
            weight=ft.FontWeight.BOLD,
        )

        # Back button (if enabled)
        if not self.disable_back:
            self._ui_components["back_button"] = ft.IconButton(
                icon=ft.Icons.ARROW_BACK,
                tooltip="返回主页",
                on_click=self._on_return_to_main,
            )

        # OpenAI Configuration Section
        self._ui_components["openai_title"] = ft.Text(
            "OpenAI 配置",
            style=ft.TextThemeStyle.HEADLINE_MEDIUM,
        )

        self._ui_components["openai_key_field"] = ft.TextField(
            label="OpenAI API Key",
            value=openai_config["api_key"],
            password=True,
            can_reveal_password=True,
            width=500,
            helper_text="支持 OpenAI、Azure OpenAI、DeepSeek 等兼容 API",
            **UIStyleConfig.get_text_field_style(),
        )

        self._ui_components["openai_url_field"] = ft.TextField(
            label="OpenAI Base URL",
            value=openai_config["base_url"],
            width=500,
            helper_text="默认: https://api.openai.com/v1",
            **UIStyleConfig.get_text_field_style(),
        )

        self._ui_components["openai_model_field"] = ft.TextField(
            label="OpenAI Model",
            value=openai_config["model"],
            width=500,
            helper_text="例如: gpt-4o-mini, gpt-4o, deepseek-chat",
            **UIStyleConfig.get_text_field_style(),
        )

        # Google Gemini Configuration Section
        self._ui_components["gemini_title"] = ft.Text(
            "Google Gemini 配置",
            style=ft.TextThemeStyle.HEADLINE_MEDIUM,
        )

        self._ui_components["gemini_key_field"] = ft.TextField(
            label="Google Gemini API Key",
            value=config["gemini_key"],
            password=True,
            can_reveal_password=True,
            width=500,
            helper_text="在 Google AI Studio 获取 API Key",
            **UIStyleConfig.get_text_field_style(),
        )

        # Claude Configuration Section (placeholder)
        self._ui_components["claude_title"] = ft.Text(
            "Claude 配置",
            style=ft.TextThemeStyle.HEADLINE_MEDIUM,
        )

        self._ui_components["claude_key_field"] = ft.TextField(
            label="Claude API Key",
            value=config["claude_key"],
            password=True,
            can_reveal_password=True,
            width=500,
            helper_text="暂未实现 Claude 引擎",
            disabled=True,
            **UIStyleConfig.get_text_field_style(),
        )


        # Action buttons
        self._ui_components["save_button"] = ft.ElevatedButton(
            "保存设置",
            icon=ft.Icons.SAVE,
            on_click=self._on_save_settings,
            style=UIStyleConfig.get_button_style("primary", "large"),
        )

        self._ui_components["test_openai_button"] = ft.OutlinedButton(
            "测试 OpenAI 连接",
            icon=ft.Icons.WIFI_FIND,
            on_click=self._on_test_openai,
            style=UIStyleConfig.get_button_style("secondary"),
        )

        self._ui_components["reset_button"] = ft.TextButton(
            "恢复默认设置",
            icon=ft.Icons.RESTORE,
            on_click=self._on_reset_to_defaults,
        )

    def _create_settings_layout(self) -> ft.Container:
        """Create the main settings layout."""
        # Header
        header_content = [self._ui_components["title"]]
        if not self.disable_back:
            header_row = ft.Row(
                [
                    self._ui_components["back_button"],
                    self._ui_components["title"],
                ],
                alignment=ft.MainAxisAlignment.START,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
            header_content = [header_row]

        header_section = ft.Container(
            content=ft.Column(header_content),
            **UIStyleConfig.get_container_style("panel", "medium"),
        )

        # OpenAI Configuration Section
        openai_section = ft.Container(
            content=ft.Column(
                [
                    self._ui_components["openai_title"],
                    self._ui_components["openai_key_field"],
                    self._ui_components["openai_url_field"],
                    self._ui_components["openai_model_field"],
                    ft.Row(
                        [self._ui_components["test_openai_button"]],
                        alignment=ft.MainAxisAlignment.START,
                    ),
                ],
                spacing=UIStyleConfig.get_spacing("medium"),
            ),
            **UIStyleConfig.get_container_style("card", "medium"),
        )

        # Gemini Configuration Section
        gemini_section = ft.Container(
            content=ft.Column(
                [
                    self._ui_components["gemini_title"],
                    self._ui_components["gemini_key_field"],
                ],
                spacing=UIStyleConfig.get_spacing("medium"),
            ),
            **UIStyleConfig.get_container_style("card", "medium"),
        )

        # Claude Configuration Section
        claude_section = ft.Container(
            content=ft.Column(
                [
                    self._ui_components["claude_title"],
                    self._ui_components["claude_key_field"],
                ],
                spacing=UIStyleConfig.get_spacing("medium"),
            ),
            **UIStyleConfig.get_container_style("card", "medium"),
        )

        # Prompt Configuration Section

        # Actions Section
        actions_section = ft.Container(
            content=ft.Row(
                [
                    self._ui_components["save_button"],
                    self._ui_components["reset_button"],
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=UIStyleConfig.get_spacing("medium"),
            ),
            **UIStyleConfig.get_container_style("panel", "medium"),
        )

        # Main layout with scrolling
        main_content = ft.Column(
            [
                header_section,
                openai_section,
                gemini_section,
                claude_section,
                actions_section,
            ],
            spacing=UIStyleConfig.get_spacing("small"),  # Reduced spacing
            scroll=ft.ScrollMode.AUTO,
        )

        return ft.Container(
            content=main_content,
            padding=UIStyleConfig.get_padding("medium"),  # Reduced padding
        )

    def _on_save_settings(self, e: ft.ControlEvent) -> None:
        """Handle save settings action."""
        try:
            # Get current values
            openai_key = self._ui_components["openai_key_field"].value or ""
            openai_url = self._ui_components["openai_url_field"].value or ""
            openai_model = self._ui_components["openai_model_field"].value or ""
            gemini_key = self._ui_components["gemini_key_field"].value or ""
            claude_key = self._ui_components["claude_key_field"].value or ""

            # Save OpenAI configuration
            self.config_service.set_openai_config(
                api_key=openai_key.strip(),
                base_url=openai_url.strip(),
                model=openai_model.strip(),
            )

            # Save other API keys
            self.config_service.set_api_key("gemini", gemini_key.strip())
            self.config_service.set_api_key("claude", claude_key.strip())


            # Show success message
            self.notification_service.show_success("设置已保存")

            # Return to main if callback provided
            if self.on_return and not self.disable_back:
                self.on_return()

        except Exception as ex:
            self.notification_service.show_error(f"保存设置失败: {str(ex)}")

    def _on_test_openai(self, e: ft.ControlEvent) -> None:
        """Test OpenAI connection."""
        try:
            # Get current OpenAI configuration
            api_key = self._ui_components["openai_key_field"].value or ""
            base_url = self._ui_components["openai_url_field"].value or ""
            model = self._ui_components["openai_model_field"].value or ""

            if not api_key.strip():
                self.notification_service.show_error("请先输入 OpenAI API Key")
                return

            # Temporarily save config for testing
            self.config_service.set_openai_config(
                api_key=api_key.strip(),
                base_url=base_url.strip(),
                model=model.strip(),
            )

            # Test by trying to create an OpenAI engine
            from ...engines.openai import OPENAI_AVAILABLE, OpenAITranslationEngine
            from ...services.file_service import FileService

            if not OPENAI_AVAILABLE:
                self.notification_service.show_error("OpenAI 库未安装，请运行: pip install openai")
                return

            # Create engine and test configuration
            file_service = FileService()
            engine = OpenAITranslationEngine(self.config_service, file_service)

            if engine.is_available:
                self.notification_service.show_success("OpenAI 连接测试成功！")
            else:
                self.notification_service.show_error("OpenAI 配置无效，请检查 API Key 和 URL")

        except Exception as ex:
            self.notification_service.show_error(f"OpenAI 连接测试失败: {str(ex)}")

    def _on_reset_to_defaults(self, e: ft.ControlEvent) -> None:
        """Reset all settings to defaults."""
        try:
            # Get default configuration
            default_config = self.config_service.DEFAULT_CONFIG

            # Update UI fields
            self._ui_components["openai_key_field"].value = ""
            self._ui_components["openai_url_field"].value = default_config["openai_base_url"]
            self._ui_components["openai_model_field"].value = default_config["openai_model"]
            self._ui_components["gemini_key_field"].value = ""
            self._ui_components["claude_key_field"].value = ""

            self.page.update()
            self.notification_service.show_success("已恢复默认设置（未保存）")

        except Exception as ex:
            self.notification_service.show_error(f"恢复默认设置失败: {str(ex)}")

    def _on_return_to_main(self, e: ft.ControlEvent) -> None:
        """Handle return to main page."""
        if self.on_return:
            self.on_return()
