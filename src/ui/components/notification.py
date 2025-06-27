"""Notification service implementation for Flet UI."""

from __future__ import annotations

from typing import Callable, final

import flet as ft


@final
class FletNotificationService:
    """Flet-based notification service implementation."""

    def __init__(self, page: ft.Page) -> None:
        """Initialize notification service with Flet page."""
        self.page = page

    def show_error(
        self,
        message: str,
        action_text: str | None = None,
        on_action: Callable[[], None] | None = None,
    ) -> None:
        """Show error notification to user."""
        snack_bar = ft.SnackBar(
            content=ft.Text(message, color=ft.Colors.ON_ERROR),
            bgcolor=ft.Colors.ERROR,
            action=action_text if action_text else None,
        )

        if on_action:
            snack_bar.on_action = lambda _: on_action()

        self.page.snack_bar = snack_bar
        self.page.snack_bar.open = True
        self.page.update()

    def show_success(self, message: str) -> None:
        """Show success notification to user."""
        snack_bar = ft.SnackBar(
            content=ft.Text(message, color=ft.Colors.ON_PRIMARY),
            bgcolor=ft.Colors.GREEN,
        )

        self.page.snack_bar = snack_bar
        self.page.snack_bar.open = True
        self.page.update()

    def show_info(self, message: str) -> None:
        """Show informational message to user."""
        snack_bar = ft.SnackBar(
            content=ft.Text(message),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        )

        self.page.snack_bar = snack_bar
        self.page.snack_bar.open = True
        self.page.update()
