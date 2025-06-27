"""Refactored main application with dependency injection and modern architecture."""

from __future__ import annotations

import logging
import os
import pathlib
from typing import final

import flet as ft

from src.core.types import (
    SupportedLanguage,
    TranslationEngine,
    TranslationProgress,
    TranslationRequest,
)
from src.services.config import ConfigurationService
from src.services.file_service import FileService
from src.services.translation import TranslationServiceCoordinator
from src.services.validation import ValidationService
from src.ui.components.notification import FletNotificationService
from src.ui.pages.settings import SettingsPage
from src.ui.styles import UIStyleConfig
from src.utils.paths import PathUtils

logger = logging.getLogger(__name__)


@final
class SubtitleTranslatorApp:
    """Main application class with dependency injection and separation of concerns."""

    def __init__(self, page: ft.Page) -> None:
        """Initialize application with dependency injection."""
        self.page = page

        # Setup logging
        self.logger = logging.getLogger(self.__class__.__name__)

        # Initialize services (dependency injection)
        self._init_services()

        # UI state
        self._ui_components: dict[str, ft.Control] = {}
        self._selected_subtitle_file: pathlib.Path | None = None
        self._selected_output_dir: pathlib.Path | None = None

        # Setup application
        self._setup_page()
        self._initialize_ui()

        # Check for initial setup requirements
        if self._needs_initial_setup():
            self._show_settings_page()

    def _init_services(self) -> None:
        """Initialize all services with proper dependency injection."""
        # Core services
        self.config_service = ConfigurationService()
        self.file_service = FileService(self.logger)
        self.notification_service = FletNotificationService(self.page)
        self.validation_service = ValidationService()

        # Translation coordinator
        self.translation_service = TranslationServiceCoordinator(
            config_service=self.config_service,
            file_service=self.file_service,
            notification_service=self.notification_service,
            validation_service=self.validation_service,
            logger=self.logger,
        )

    def _setup_page(self) -> None:
        """Configure page settings with modern theme."""
        self.page.title = "字幕翻译软件"
        self.page.window.width = UIStyleConfig.COMPONENT_WIDTH + 70  # Comfortable padding
        self.page.window.height = UIStyleConfig.WINDOW_HEIGHT
        self.page.window.min_width = UIStyleConfig.MIN_WINDOW_WIDTH
        self.page.padding = UIStyleConfig.get_padding("medium")  # Reduced from large
        self.page.theme_mode = ft.ThemeMode.SYSTEM
        self.page.theme = UIStyleConfig.create_theme("blue")
        self.page.scroll = ft.ScrollMode.AUTO

    def _initialize_ui(self) -> None:
        """Initialize the user interface with proper component separation."""
        self._create_ui_components()
        self._setup_file_pickers()
        self._build_main_layout()
        self._add_file_pickers_to_overlay()
        self._refresh_engine_dropdown()

    def _create_ui_components(self) -> None:
        """Create all UI components with proper styling."""
        # Title
        self._ui_components["title"] = ft.Text(
            "字幕翻译软件",
            style=ft.TextThemeStyle.HEADLINE_LARGE,
            weight=ft.FontWeight.BOLD,
        )

        # Engine selection
        dropdown_style = UIStyleConfig.get_dropdown_style()
        self._ui_components["engine_dropdown"] = ft.Dropdown(
            label="选择翻译引擎",
            options=[],
            on_change=self._on_engine_change,
            border_radius=dropdown_style["border_radius"],
            width=dropdown_style["width"],
            expand=True,  # Make dropdown responsive
        )

        # Settings button
        self._ui_components["settings_button"] = ft.IconButton(
            icon=ft.Icons.SETTINGS,
            tooltip="设置",
            on_click=self._on_open_settings,
        )

        # Language selection
        self._ui_components["language_dropdown"] = ft.Dropdown(
            label="选择源语言",
            options=[ft.dropdown.Option(lang.value) for lang in SupportedLanguage if lang != SupportedLanguage.CHINESE],
            value=SupportedLanguage.ENGLISH.value,
            border_radius=dropdown_style["border_radius"],
            width=dropdown_style["width"],
            expand=True,  # Make dropdown responsive
        )

        # Target language (could be made configurable later)
        self._ui_components["target_language_text"] = ft.Text(
            f"目标语言: {SupportedLanguage.CHINESE.value}",
            style=ft.TextThemeStyle.BODY_MEDIUM,
        )

        # Prompt input
        self._ui_components["prompt_input"] = ft.TextField(
            label="翻译提示词",
            value=self.config_service.get_prompt(),
            multiline=True,
            min_lines=3,
            max_lines=3,
            width=UIStyleConfig.COMPONENT_WIDTH,
            on_change=self._on_prompt_change,
            border_radius=UIStyleConfig.RADIUS_MEDIUM,
        )

        # File selection displays
        self._ui_components["subtitle_file_text"] = ft.Text(
            "未选择字幕文件",
            style=ft.TextThemeStyle.BODY_MEDIUM,
            color=ft.Colors.ON_SURFACE,
        )

        self._ui_components["output_dir_text"] = ft.Text(
            "未选择输出目录",
            style=ft.TextThemeStyle.BODY_MEDIUM,
            color=ft.Colors.ON_SURFACE,
        )

        # Action buttons
        self._ui_components["translate_button"] = ft.ElevatedButton(
            "开始翻译",
            icon=ft.Icons.TRANSLATE,
            on_click=self._on_translate,
            style=UIStyleConfig.get_button_style("primary", "large"),
            width=UIStyleConfig.BUTTON_WIDTH,
        )

        self._ui_components["reset_button"] = ft.OutlinedButton(
            "重置",
            icon=ft.Icons.REFRESH,
            on_click=self._on_reset,
            style=UIStyleConfig.get_button_style("secondary", "large"),
            width=UIStyleConfig.BUTTON_WIDTH,
        )

        # Progress bar
        self._ui_components["progress_bar"] = ft.ProgressBar(
            width=UIStyleConfig.COMPONENT_WIDTH,
            height=8,
            visible=False,
        )

        self._ui_components["progress_text"] = ft.Text(
            "",
            style=ft.TextThemeStyle.BODY_SMALL,
            visible=False,
        )

    def _setup_file_pickers(self) -> None:
        """Setup file picker components."""
        # Subtitle file picker
        self.subtitle_picker = ft.FilePicker(on_result=self._on_subtitle_file_selected)

        # Output directory picker
        self.output_picker = ft.FilePicker(on_result=self._on_output_directory_selected)

        # File selection buttons
        self._ui_components["select_subtitle_button"] = ft.ElevatedButton(
            "选择字幕文件",
            icon=ft.Icons.UPLOAD_FILE,
            on_click=self._on_select_subtitle_file,
            style=UIStyleConfig.get_button_style(),
        )

        self._ui_components["select_output_button"] = ft.ElevatedButton(
            "选择输出目录",
            icon=ft.Icons.FOLDER,
            on_click=self._on_select_output_dir,
            style=UIStyleConfig.get_button_style(),
        )

    def _add_file_pickers_to_overlay(self) -> None:
        """Add file pickers to page overlay after UI is built."""
        self.page.overlay.extend([self.subtitle_picker, self.output_picker])
        self.page.update()

    def _build_main_layout(self) -> None:
        """Build the main application layout with proper spacing."""
        # Header section
        header_section = ft.Container(
            content=ft.Row(
                [
                    self._ui_components["title"],
                    self._ui_components["settings_button"],
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            **UIStyleConfig.get_container_style("panel", "medium"),
        )

        # Configuration section - more compact horizontal layout for dropdowns
        config_section = ft.Container(
            content=ft.Column(
                [
                    ft.Text("翻译配置", style=ft.TextThemeStyle.HEADLINE_SMALL),
                    ft.Row(
                        [
                            self._ui_components["engine_dropdown"],
                            self._ui_components["language_dropdown"],
                        ],
                        spacing=UIStyleConfig.get_spacing("medium"),
                    ),
                    self._ui_components["target_language_text"],
                    self._ui_components["prompt_input"],
                ],
                spacing=UIStyleConfig.get_spacing("medium"),  # Comfortable spacing
            ),
            padding=UIStyleConfig.get_padding("medium"),  # Comfortable padding
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=UIStyleConfig.RADIUS_MEDIUM,
        )

        # File selection section - more compact
        file_section = ft.Container(
            content=ft.Column(
                [
                    ft.Text("文件选择", style=ft.TextThemeStyle.HEADLINE_SMALL),
                    ft.Row(
                        [
                            self._ui_components["select_subtitle_button"],
                            self._ui_components["subtitle_file_text"],
                        ],
                        spacing=UIStyleConfig.get_spacing("medium"),
                    ),
                    ft.Row(
                        [
                            self._ui_components["select_output_button"],
                            self._ui_components["output_dir_text"],
                        ],
                        spacing=UIStyleConfig.get_spacing("medium"),
                    ),
                ],
                spacing=UIStyleConfig.get_spacing("medium"),  # Comfortable spacing
            ),
            padding=UIStyleConfig.get_padding("medium"),  # Comfortable padding
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=UIStyleConfig.RADIUS_MEDIUM,
        )

        # Action section - more compact
        action_section = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            self._ui_components["translate_button"],
                            self._ui_components["reset_button"],
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=UIStyleConfig.get_spacing("medium"),
                    ),
                    self._ui_components["progress_bar"],
                    self._ui_components["progress_text"],
                ],
                spacing=UIStyleConfig.get_spacing("medium"),
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=UIStyleConfig.get_padding("medium"),
        )

        # Main layout
        main_content = ft.Column(
            [
                header_section,
                config_section,
                file_section,
                action_section,
            ],
            spacing=UIStyleConfig.get_spacing("medium"),  # Comfortable spacing
            scroll=ft.ScrollMode.AUTO,
        )

        self.page.add(main_content)

    def _on_select_subtitle_file(self, e: ft.ControlEvent) -> None:
        """Handle subtitle file selection button click."""
        try:
            self.subtitle_picker.pick_files(
                allowed_extensions=["srt", "ass"],
                allow_multiple=False,
                dialog_title="选择字幕文件",
                initial_directory=os.path.expanduser("~"),  # Default to home directory
            )
        except Exception as ex:
            self.logger.error(f"Failed to open file picker: {ex}")
            self.notification_service.show_error(f"打开文件选择器失败: {str(ex)}")

    def _on_select_output_dir(self, e: ft.ControlEvent) -> None:
        """Handle output directory selection button click."""
        try:
            self.output_picker.get_directory_path(
                dialog_title="选择输出目录",
            )
        except Exception as ex:
            self.logger.error(f"Failed to open directory picker: {ex}")
            self.notification_service.show_error(f"打开目录选择器失败: {str(ex)}")

    def _needs_initial_setup(self) -> bool:
        """Check if initial API key setup is required."""
        available_engines = self.translation_service.get_available_engines()
        return len(available_engines) == 0

    def _refresh_engine_dropdown(self) -> None:
        """Refresh engine dropdown options based on available engines."""
        available_engines = self.translation_service.get_available_engines()
        dropdown = self._ui_components["engine_dropdown"]

        dropdown.options = [ft.dropdown.Option(engine_name) for engine_name in available_engines]

        # Set default selection
        default_engine = self.translation_service.get_default_engine()
        if default_engine:
            dropdown.value = default_engine

        self.page.update()

    def _on_engine_change(self, e: ft.ControlEvent) -> None:
        """Handle engine selection change."""
        selected_engine = e.control.value
        if selected_engine and not self.translation_service.is_engine_available(selected_engine):
            self.notification_service.show_error(
                f"翻译引擎 {selected_engine} 未正确配置",
                action_text="去设置",
                on_action=self._show_settings_page,
            )

    def _on_prompt_change(self, e: ft.ControlEvent) -> None:
        """Handle prompt input change."""
        prompt = e.control.value
        if prompt and prompt.strip():
            try:
                self.config_service.set_prompt(prompt.strip())
            except Exception as ex:
                self.logger.warning(f"Failed to save prompt: {ex}")

    def _on_subtitle_file_selected(self, e: ft.FilePickerResultEvent) -> None:
        """Handle subtitle file selection."""
        if e.files and len(e.files) > 0:
            file_path = pathlib.Path(e.files[0].path)
            self._selected_subtitle_file = file_path

            # Update display
            display_path = PathUtils.to_relative_path(file_path)
            self._ui_components["subtitle_file_text"].value = display_path
            self._ui_components["subtitle_file_text"].color = ft.Colors.ON_SURFACE

            # Auto-select output directory to same location
            if not self._selected_output_dir:
                self._selected_output_dir = file_path.parent
                output_display = PathUtils.to_relative_path(file_path.parent)
                self._ui_components["output_dir_text"].value = output_display
                self._ui_components["output_dir_text"].color = ft.Colors.ON_SURFACE
        else:
            self._selected_subtitle_file = None
            self._ui_components["subtitle_file_text"].value = "未选择字幕文件"
            self._ui_components["subtitle_file_text"].color = ft.Colors.ON_SURFACE

        self.page.update()

    def _on_output_directory_selected(self, e: ft.FilePickerResultEvent) -> None:
        """Handle output directory selection."""
        if e.path:
            dir_path = pathlib.Path(e.path)
            self._selected_output_dir = dir_path

            # Update display
            display_path = PathUtils.to_relative_path(dir_path)
            self._ui_components["output_dir_text"].value = display_path
            self._ui_components["output_dir_text"].color = ft.Colors.ON_SURFACE
        else:
            self._selected_output_dir = None
            self._ui_components["output_dir_text"].value = "未选择输出目录"
            self._ui_components["output_dir_text"].color = ft.Colors.ON_SURFACE

        self.page.update()

    def _on_translate(self, e: ft.ControlEvent) -> None:
        """Handle translation request with comprehensive error handling."""
        try:
            # Create translation request
            request = self._create_translation_request()

            # Start translation with progress tracking
            self._start_translation(request)

        except Exception as ex:
            self.logger.error(f"Translation failed: {ex}")
            self.notification_service.show_error(f"翻译失败: {str(ex)}")

    def _create_translation_request(self) -> TranslationRequest:
        """Create translation request from current UI state."""
        # Get selected engine
        engine_name = self._ui_components["engine_dropdown"].value
        if not engine_name:
            raise ValueError("请选择翻译引擎")

        # Map engine name to enum
        engine_enum = None
        for engine in TranslationEngine:
            if engine.value == engine_name:
                engine_enum = engine
                break

        if not engine_enum:
            raise ValueError(f"不支持的翻译引擎: {engine_name}")

        # Get source language
        source_lang_name = self._ui_components["language_dropdown"].value
        source_lang = None
        for lang in SupportedLanguage:
            if lang.value == source_lang_name:
                source_lang = lang
                break

        if not source_lang:
            raise ValueError(f"不支持的源语言: {source_lang_name}")

        # Validate file selections
        if not self._selected_subtitle_file:
            raise ValueError("请选择字幕文件")

        if not self._selected_output_dir:
            raise ValueError("请选择输出目录")

        # Get prompt
        prompt = self._ui_components["prompt_input"].value

        return TranslationRequest(
            engine=engine_enum,
            subtitle_file=self._selected_subtitle_file,
            output_directory=self._selected_output_dir,
            source_language=source_lang,
            target_language=SupportedLanguage.CHINESE,
            prompt=prompt if prompt and prompt.strip() else None,
        )

    def _start_translation(self, request: TranslationRequest) -> None:
        """Start translation process with UI updates."""
        # Disable UI during translation
        self._set_ui_enabled(False)
        self._show_progress(True)

        try:
            # Execute translation with progress callback
            output_path = self.translation_service.translate(
                request,
                progress_callback=self._update_progress,
            )

            # Show success message
            self.notification_service.show_success(f"翻译完成! 输出文件: {PathUtils.to_relative_path(output_path)}")

        except Exception as ex:
            # Show error message
            self.notification_service.show_error(f"翻译失败: {str(ex)}")
            raise

        finally:
            # Re-enable UI
            self._set_ui_enabled(True)
            self._show_progress(False)

    def _update_progress(self, progress: TranslationProgress) -> None:
        """Update progress display."""
        progress_bar = self._ui_components["progress_bar"]
        progress_text = self._ui_components["progress_text"]

        # Update progress bar
        progress_bar.value = progress.percentage / 100.0

        # Update progress text
        status_msg = progress.status_message or f"处理中 {progress.current_chunk}/{progress.total_chunks}"
        progress_text.value = status_msg

        self.page.update()

    def _show_progress(self, show: bool) -> None:
        """Show or hide progress indicators."""
        self._ui_components["progress_bar"].visible = show
        self._ui_components["progress_text"].visible = show

        if not show:
            self._ui_components["progress_bar"].value = 0
            self._ui_components["progress_text"].value = ""

        self.page.update()

    def _set_ui_enabled(self, enabled: bool) -> None:
        """Enable or disable UI components during translation."""
        components_to_toggle = [
            "engine_dropdown",
            "language_dropdown",
            "prompt_input",
            "select_subtitle_button",
            "select_output_button",
            "translate_button",
            "reset_button",
            "settings_button",
        ]

        for component_name in components_to_toggle:
            component = self._ui_components.get(component_name)
            if component and hasattr(component, "disabled"):
                component.disabled = not enabled

        self.page.update()

    def _on_reset(self, e: ft.ControlEvent) -> None:
        """Handle reset button click."""
        # Clear file selections
        self._selected_subtitle_file = None
        self._selected_output_dir = None

        # Reset UI components
        self._ui_components["subtitle_file_text"].value = "未选择字幕文件"
        self._ui_components["subtitle_file_text"].color = ft.Colors.ON_SURFACE

        self._ui_components["output_dir_text"].value = "未选择输出目录"
        self._ui_components["output_dir_text"].color = ft.Colors.ON_SURFACE

        self._ui_components["engine_dropdown"].value = None
        self._ui_components["language_dropdown"].value = SupportedLanguage.ENGLISH.value

        # Reset prompt to default
        self._ui_components["prompt_input"].value = self.config_service.get_prompt()

        self.page.update()

    def _on_open_settings(self, e: ft.ControlEvent) -> None:
        """Handle settings button click."""
        self._show_settings_page()

    def _show_settings_page(self) -> None:
        """Show the settings page with proper configuration options."""
        settings_page = SettingsPage(
            page=self.page,
            config_service=self.config_service,
            notification_service=self.notification_service,
            on_return=self._on_return_from_settings,
            disable_back=self._needs_initial_setup(),
        )
        settings_page.show()

    def _on_return_from_settings(self) -> None:
        """Handle return from settings page."""
        # Refresh engine availability after potential configuration changes
        self.translation_service.refresh_engine_availability()
        self._refresh_engine_dropdown()

        # Recreate the main UI
        self.page.clean()
        # Clear overlay when cleaning page to prevent duplicate file pickers
        self.page.overlay.clear()
        self._initialize_ui()


def main(page: ft.Page) -> None:
    """Main application entry point with proper error handling."""
    try:
        # Setup basic logging
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        )
        # Create and run application
        SubtitleTranslatorApp(page)

    except Exception as e:
        # Fallback error handling
        logging.error(f"Application failed to start: {e}")
        page.snack_bar = ft.SnackBar(
            content=ft.Text(f"应用程序启动失败: {str(e)}"),
            bgcolor=ft.Colors.ERROR,
        )
        page.snack_bar.open = True
        page.update()


if __name__ == "__main__":
    ft.app(target=main)
