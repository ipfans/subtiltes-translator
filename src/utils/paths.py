"""Path utilities with modern type hints and improved error handling."""

from __future__ import annotations

import os
import pathlib
from typing import final


@final
class PathUtils:
    """Utility class for path operations with better type safety."""

    @staticmethod
    def to_relative_path(path: pathlib.Path | str) -> str:
        """Convert absolute path to relative path from home directory."""
        path_obj = pathlib.Path(path)
        home_dir = pathlib.Path.home()

        try:
            # Handle macOS volume paths
            if os.name == "posix" and str(path_obj).startswith("/Volumes/"):
                parts = path_obj.parts
                if len(parts) > 3:
                    path_obj = pathlib.Path("/") / pathlib.Path(*parts[3:])

            # Try to make relative to home directory
            relative_path = path_obj.relative_to(home_dir)
            return str(pathlib.Path("~") / relative_path)

        except ValueError:
            # Path is not relative to home directory
            return str(path_obj)

    @staticmethod
    def ensure_directory_exists(directory: pathlib.Path) -> None:
        """Ensure directory exists, creating parent directories as needed."""
        directory.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def is_safe_path(path: pathlib.Path, base_path: pathlib.Path) -> bool:
        """Check if path is safe (within base path, no directory traversal)."""
        try:
            path.resolve().relative_to(base_path.resolve())
            return True
        except ValueError:
            return False

    @staticmethod
    def get_unique_filename(directory: pathlib.Path, filename: str) -> pathlib.Path:
        """Get a unique filename in the directory by adding numbers if needed."""
        base_path = directory / filename

        if not base_path.exists():
            return base_path

        stem = base_path.stem
        suffix = base_path.suffix
        counter = 1

        while True:
            new_name = f"{stem}_{counter}{suffix}"
            new_path = directory / new_name
            if not new_path.exists():
                return new_path
            counter += 1

    @staticmethod
    def validate_filename(filename: str) -> bool:
        """Validate filename doesn't contain invalid characters."""
        # Invalid characters for most filesystems
        invalid_chars = '<>:"/\\|?*'

        # Check for invalid characters
        if any(char in filename for char in invalid_chars):
            return False

        # Check for reserved names on Windows
        reserved_names = {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            "COM1",
            "COM2",
            "COM3",
            "COM4",
            "COM5",
            "COM6",
            "COM7",
            "COM8",
            "COM9",
            "LPT1",
            "LPT2",
            "LPT3",
            "LPT4",
            "LPT5",
            "LPT6",
            "LPT7",
            "LPT8",
            "LPT9",
        }

        name_upper = pathlib.Path(filename).stem.upper()
        if name_upper in reserved_names:
            return False

        # Check length
        if len(filename) > 255:
            return False

        return True
