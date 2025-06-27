"""UI styling configuration and theme management."""

from __future__ import annotations

from typing import final

import flet as ft


@final
class UIStyleConfig:
    """Centralized UI styling configuration following design system principles."""

    # Layout dimensions
    COMPONENT_WIDTH = 580  # Comfortable width
    DROPDOWN_WIDTH = 280   # Comfortable dropdown width
    BUTTON_WIDTH = 140     # Comfortable button width
    WINDOW_HEIGHT = 600    # Comfortable window height
    MIN_WINDOW_WIDTH = 500 # Minimum responsive width

    # Spacing and padding (comfortable but not excessive)
    SPACING_SMALL = 10
    SPACING_MEDIUM = 16
    SPACING_LARGE = 20
    PADDING_SMALL = 10
    PADDING_MEDIUM = 16
    PADDING_LARGE = 20

    # Border radius
    RADIUS_SMALL = 5
    RADIUS_MEDIUM = 10
    RADIUS_LARGE = 15

    # Colors (can be customized per theme)
    PRIMARY_COLOR = "blue"
    SUCCESS_COLOR = "green"
    ERROR_COLOR = "red"
    WARNING_COLOR = "orange"

    @classmethod
    def get_button_style(
        cls,
        variant: str = "primary",
        size: str = "medium",
    ) -> ft.ButtonStyle:
        """Get button style with variant and size options."""
        radius = cls.RADIUS_MEDIUM

        if size == "small":
            radius = cls.RADIUS_SMALL
        elif size == "large":
            radius = cls.RADIUS_LARGE

        return ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=radius))

    @classmethod
    def get_container_style(
        cls,
        variant: str = "default",
        padding: str = "medium",
    ) -> dict[str, object]:
        """Get container style with variant and padding options."""
        padding_value = cls.PADDING_MEDIUM

        if padding == "small":
            padding_value = cls.PADDING_SMALL
        elif padding == "large":
            padding_value = cls.PADDING_LARGE

        base_style = {
            "border_radius": cls.RADIUS_MEDIUM,
            "padding": padding_value,
        }

        if variant == "card":
            base_style["bgcolor"] = ft.Colors.SURFACE_CONTAINER_HIGHEST
            base_style["border"] = ft.border.all(1, ft.Colors.OUTLINE)
        elif variant == "panel":
            base_style["bgcolor"] = ft.Colors.SURFACE

        return base_style

    @classmethod
    def get_text_field_style(cls) -> dict[str, object]:
        """Get text field style."""
        return {
            "border_radius": cls.RADIUS_MEDIUM,
            "border_color": ft.Colors.OUTLINE,
            "focused_border_color": ft.Colors.PRIMARY,
        }

    @classmethod
    def get_dropdown_style(cls, page_width: int | None = None) -> dict[str, int | None]:
        """Get responsive dropdown style."""
        width = cls.DROPDOWN_WIDTH
        if page_width:
            # Make dropdown responsive - use 40% of page width but not less than 200px
            responsive_width = max(200, int(page_width * 0.4))
            width = min(width, responsive_width)
        
        return {
            "border_radius": cls.RADIUS_MEDIUM,
            "width": width,
        }

    @classmethod
    def create_theme(cls, color_scheme_seed: str = "blue") -> ft.Theme:
        """Create application theme."""
        return ft.Theme(
            color_scheme_seed=color_scheme_seed,
            use_material3=True,
        )

    @classmethod
    def get_spacing(cls, size: str = "medium") -> int:
        """Get spacing value by size name."""
        spacing_map = {
            "small": cls.SPACING_SMALL,
            "medium": cls.SPACING_MEDIUM,
            "large": cls.SPACING_LARGE,
        }
        return spacing_map.get(size, cls.SPACING_MEDIUM)

    @classmethod
    def get_padding(cls, size: str = "medium") -> int:
        """Get padding value by size name."""
        padding_map = {
            "small": cls.PADDING_SMALL,
            "medium": cls.PADDING_MEDIUM,
            "large": cls.PADDING_LARGE,
        }
        return padding_map.get(size, cls.PADDING_MEDIUM)

    @classmethod
    def get_responsive_layout(cls, page_width: int) -> dict[str, object]:
        """Get responsive layout configuration based on page width."""
        if page_width < cls.MIN_WINDOW_WIDTH:
            return {
                "use_compact_layout": True,
                "dropdown_width": 200,
                "button_width": 100,
                "padding": cls.PADDING_SMALL,
                "spacing": cls.SPACING_SMALL,
            }
        elif page_width < cls.COMPONENT_WIDTH:
            return {
                "use_compact_layout": True,
                "dropdown_width": int(page_width * 0.4),
                "button_width": cls.BUTTON_WIDTH,
                "padding": cls.PADDING_MEDIUM,
                "spacing": cls.SPACING_MEDIUM,
            }
        else:
            return {
                "use_compact_layout": False,
                "dropdown_width": cls.DROPDOWN_WIDTH,
                "button_width": cls.BUTTON_WIDTH,
                "padding": cls.PADDING_MEDIUM,
                "spacing": cls.SPACING_MEDIUM,
            }
