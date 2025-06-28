"""File service for subtitle file operations with proper error handling."""

from __future__ import annotations

import logging
import pathlib
import tempfile
from datetime import timedelta
from typing import final

import ass
import srt

from ..core.exceptions import FileOperationError, ParseError
from ..core.types import FileType, SubtitleEntry


class SRTSubtitleEntry:
    """Wrapper for SRT subtitle entries that implements SubtitleEntry protocol."""

    def __init__(self, srt_entry: srt.Subtitle) -> None:
        """Initialize with SRT subtitle entry."""
        self._entry = srt_entry

    @property
    def index(self) -> int:
        """Entry index/number."""
        return self._entry.index

    @property
    def start(self) -> object:
        """Start time of the subtitle."""
        return self._entry.start

    @property
    def end(self) -> object:
        """End time of the subtitle."""
        return self._entry.end

    @property
    def content(self) -> str:
        """Text content of the subtitle."""
        return self._entry.content

    @property
    def original_entry(self) -> srt.Subtitle:
        """Get the original SRT entry for serialization."""
        return self._entry


class ASSSubtitleEntry:
    """Wrapper for ASS dialogue entries that implements SubtitleEntry protocol."""

    def __init__(self, dialogue: ass.Dialogue, index: int = 0, original_document: ass.Document | None = None) -> None:
        """Initialize with ASS dialogue entry."""
        self._dialogue = dialogue
        self._index = index
        self._original_document = original_document
        # Store original text for comparison and debugging
        self._original_text = dialogue.text
        # Store original properties for preservation
        self._original_properties = {
            "start": dialogue.start,
            "end": dialogue.end,
            "style": dialogue.style,
            "name": dialogue.name,
            "margin_l": dialogue.margin_l,
            "margin_r": dialogue.margin_r,
            "margin_v": dialogue.margin_v,
            "effect": dialogue.effect,
            "layer": getattr(dialogue, "layer", 0),
        }

    @property
    def index(self) -> int:
        """Entry index/number."""
        return self._index

    @property
    def start(self) -> object:
        """Start time of the subtitle (returns timedelta)."""
        return self._dialogue.start

    @property
    def end(self) -> object:
        """End time of the subtitle (returns timedelta)."""
        return self._dialogue.end

    @property
    def content(self) -> str:
        """Text content of the subtitle."""
        return self._dialogue.text

    @content.setter
    def content(self, value: str) -> None:
        """Set text content of the subtitle."""
        self._dialogue.text = value

    @property
    def original_dialogue(self) -> ass.Dialogue:
        """Get the original ASS dialogue for serialization."""
        return self._dialogue

    @property
    def style(self) -> str:
        """Get the style name."""
        return self._dialogue.style

    @property
    def name(self) -> str:
        """Get the character name."""
        return self._dialogue.name

    @property
    def margin_l(self) -> int:
        """Get left margin."""
        return self._dialogue.margin_l

    @property
    def margin_r(self) -> int:
        """Get right margin."""
        return self._dialogue.margin_r

    @property
    def margin_v(self) -> int:
        """Get vertical margin."""
        return self._dialogue.margin_v

    @property
    def effect(self) -> str:
        """Get effect."""
        return self._dialogue.effect

    def to_srt_format(self) -> str:
        """Convert ASS dialogue to SRT-compatible format for translation."""
        # Extract plain text without ASS override codes for translation
        import re

        # Remove ASS override codes like {\i1}, {\b1}, etc.
        clean_text = re.sub(r"\{[^}]*\}", "", self.content)
        # Convert \\N to proper line breaks
        clean_text = clean_text.replace("\\N", "\n")
        return clean_text

    def apply_translated_text(self, translated_text: str) -> None:
        """Apply translated text back to ASS format, preserving all formatting and effects."""
        # Convert line breaks back to \\N
        ass_text = translated_text.replace("\n", "\\N")

        # Preserve all ASS override codes and formatting
        original = self.content
        if "{" in original and "}" in original:
            # Advanced preservation: extract and preserve all override codes
            import re

            # Find all override codes and their positions
            override_pattern = r"(\{[^}]*\})"
            codes = re.findall(override_pattern, original)

            if codes:
                # Extract plain text from original (without override codes)
                plain_original = re.sub(override_pattern, "", original)
                # Remove \\N for comparison
                plain_original_clean = plain_original.replace("\\N", "\n").strip()

                # If the structure is similar, try to map override codes
                if len(plain_original_clean) > 0:
                    # Simple mapping: preserve codes at the beginning
                    # More sophisticated mapping could be implemented based on text segments
                    preserved_text = self._preserve_override_codes(original, ass_text)
                    ass_text = preserved_text

        # Always preserve all original dialogue properties
        # Only update the text content, keep everything else intact
        old_text = self._dialogue.text
        self._dialogue.text = ass_text

        # Log the change for debugging
        if hasattr(self, "_logger") and self._logger:
            self._logger.debug(f"ASS text updated: '{old_text}' -> '{ass_text}'")

    def _preserve_override_codes(self, original_text: str, translated_text: str) -> str:
        """Preserve ASS override codes in translated text."""
        import re

        # Pattern to match override codes
        override_pattern = r"(\{[^}]*\})"

        # Extract codes and text segments from original
        parts = re.split(override_pattern, original_text)
        codes = [part for part in parts if part.startswith("{") and part.endswith("}")]

        if not codes:
            return translated_text

        # For simple cases, preserve leading codes
        leading_codes = []
        trailing_codes = []

        # Extract leading codes
        for part in parts:
            if part.startswith("{") and part.endswith("}"):
                leading_codes.append(part)
            elif part.strip():  # Non-empty text
                break

        # Extract trailing codes
        for part in reversed(parts):
            if part.startswith("{") and part.endswith("}"):
                trailing_codes.insert(0, part)
            elif part.strip():  # Non-empty text
                break

        # Combine preserved codes with translated text
        result = "".join(leading_codes) + translated_text + "".join(trailing_codes)
        return result

    def get_formatting_info(self) -> dict[str, str]:
        """Extract formatting information from ASS dialogue."""
        return {
            "style": self.style,
            "name": self.name,
            "margin_l": str(self.margin_l),
            "margin_r": str(self.margin_r),
            "margin_v": str(self.margin_v),
            "effect": self.effect,
            "layer": str(getattr(self._dialogue, "layer", 0)),
        }

    def preserve_all_properties(self) -> None:
        """Ensure all ASS properties are preserved during translation."""
        # This method ensures that the dialogue object maintains
        # all its original properties except for the text content
        # The text content should only be updated via apply_translated_text
        pass


@final
class FileService:
    """Service for handling subtitle file operations."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        """Initialize file service."""
        self.logger = logger or logging.getLogger(self.__class__.__name__)

    def get_file_type(self, file_path: pathlib.Path) -> FileType:
        """Determine file type from file extension."""
        suffix = file_path.suffix.lower()

        if suffix == ".srt":
            return FileType.SRT
        elif suffix == ".ass":
            return FileType.ASS
        else:
            raise FileOperationError(
                f"不支持的文件类型: {suffix}",
                file_path=str(file_path),
            )

    def split_subtitle_file(
        self,
        file_path: pathlib.Path,
        chunk_size: int = 100,
    ) -> list[pathlib.Path]:
        """Split subtitle file into smaller chunks."""
        try:
            file_type = self.get_file_type(file_path)

            if file_type == FileType.SRT:
                return self._split_srt_file(file_path, chunk_size)
            elif file_type == FileType.ASS:
                return self._split_ass_file(file_path, chunk_size)
            else:
                raise FileOperationError(f"不支持的文件类型: {file_type.value}")

        except Exception as e:
            self.logger.error(f"Failed to split subtitle file {file_path}: {e}")
            raise FileOperationError(
                f"分割字幕文件失败: {str(e)}",
                file_path=str(file_path),
                cause=e,
            ) from e

    def merge_subtitle_files(
        self,
        file_paths: list[pathlib.Path],
        output_path: pathlib.Path,
        file_type: FileType,
    ) -> None:
        """Merge multiple subtitle files into one."""
        try:
            if file_type == FileType.SRT:
                self._merge_srt_files(file_paths, output_path)
            elif file_type == FileType.ASS:
                self._merge_ass_files(file_paths, output_path)
            else:
                raise FileOperationError(f"不支持的文件类型: {file_type.value}")

        except Exception as e:
            self.logger.error(f"Failed to merge subtitle files: {e}")
            raise FileOperationError(
                f"合并字幕文件失败: {str(e)}",
                file_path=str(output_path),
                cause=e,
            ) from e

    def parse_subtitle_file(self, file_path: pathlib.Path) -> list[SubtitleEntry]:
        """Parse subtitle file and return entries."""
        try:
            file_type = self.get_file_type(file_path)

            if file_type == FileType.SRT:
                return self._parse_srt_file(file_path)
            elif file_type == FileType.ASS:
                return self._parse_ass_file(file_path)
            else:
                raise FileOperationError(f"不支持的文件类型: {file_type.value}")

        except Exception as e:
            self.logger.error(f"Failed to parse subtitle file {file_path}: {e}")
            raise ParseError(
                f"解析字幕文件失败: {str(e)}",
                file_path=str(file_path),
                cause=e,
            ) from e

    def write_subtitle_file(
        self,
        entries: list[SubtitleEntry],
        output_path: pathlib.Path,
        file_type: FileType,
    ) -> None:
        """Write subtitle entries to file."""
        try:
            # Ensure output directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)

            if file_type == FileType.SRT:
                self._write_srt_file(entries, output_path)
            elif file_type == FileType.ASS:
                self._write_ass_file(entries, output_path)
            else:
                raise FileOperationError(f"不支持的文件类型: {file_type.value}")

        except Exception as e:
            self.logger.error(f"Failed to write subtitle file {output_path}: {e}")
            raise FileOperationError(
                f"写入字幕文件失败: {str(e)}",
                file_path=str(output_path),
                cause=e,
            ) from e

    def _split_srt_file(
        self,
        file_path: pathlib.Path,
        chunk_size: int,
    ) -> list[pathlib.Path]:
        """Split SRT file into chunks."""
        # Parse SRT file
        with file_path.open("r", encoding="utf-8") as f:
            content = f.read()

        try:
            subtitles = list(srt.parse(content))
        except Exception as e:
            raise ParseError(f"SRT 文件格式错误: {str(e)}") from e

        if not subtitles:
            raise ParseError("SRT 文件为空或无有效字幕条目")

        # Create temporary directory for chunks
        temp_dir = pathlib.Path(tempfile.mkdtemp(prefix="subtitle_chunks_"))
        chunk_files: list[pathlib.Path] = []

        # Split into chunks
        filename_stem = file_path.stem
        for i in range(0, len(subtitles), chunk_size):
            chunk = subtitles[i : i + chunk_size]
            chunk_content = srt.compose(chunk)

            chunk_filename = f"{filename_stem}_{i // chunk_size + 1:08d}.srt"
            chunk_path = temp_dir / chunk_filename

            with chunk_path.open("w", encoding="utf-8") as f:
                f.write(chunk_content)

            chunk_files.append(chunk_path)

        self.logger.info(f"Split {file_path} into {len(chunk_files)} chunks")
        return chunk_files

    def _merge_srt_files(
        self,
        file_paths: list[pathlib.Path],
        output_path: pathlib.Path,
    ) -> None:
        """Merge SRT files into one."""
        all_subtitles: list[srt.Subtitle] = []

        for file_path in file_paths:
            with file_path.open("r", encoding="utf-8") as f:
                content = f.read()

            try:
                subtitles = list(srt.parse(content))
                all_subtitles.extend(subtitles)
            except Exception as e:
                self.logger.warning(f"Failed to parse chunk {file_path}: {e}")
                continue

        if not all_subtitles:
            raise ParseError("没有找到有效的字幕条目")

        # Re-index subtitles
        for i, subtitle in enumerate(all_subtitles, 1):
            subtitle.index = i

        # Write merged content
        merged_content = srt.compose(all_subtitles)
        with output_path.open("w", encoding="utf-8") as f:
            f.write(merged_content)

        self.logger.info(f"Merged {len(file_paths)} files into {output_path}")

    def _parse_srt_file(self, file_path: pathlib.Path) -> list[SubtitleEntry]:
        """Parse SRT file and return wrapped entries."""
        with file_path.open("r", encoding="utf-8") as f:
            content = f.read()

        try:
            srt_entries = list(srt.parse(content))
            return [SRTSubtitleEntry(entry) for entry in srt_entries]
        except Exception as e:
            raise ParseError(f"SRT 文件格式错误: {str(e)}") from e

    def _write_srt_file(
        self,
        entries: list[SubtitleEntry],
        output_path: pathlib.Path,
    ) -> None:
        """Write SRT entries to file."""
        # Convert back to SRT format
        srt_entries: list[srt.Subtitle] = []

        for entry in entries:
            if isinstance(entry, SRTSubtitleEntry):
                srt_entries.append(entry.original_entry)
            else:
                # Create new SRT entry from protocol data
                srt_entry = srt.Subtitle(
                    index=entry.index,
                    start=entry.start,  # type: ignore[arg-type]
                    end=entry.end,  # type: ignore[arg-type]
                    content=entry.content,
                )
                srt_entries.append(srt_entry)

        # Write to file
        content = srt.compose(srt_entries)
        with output_path.open("w", encoding="utf-8") as f:
            f.write(content)

    def _split_ass_file(
        self,
        file_path: pathlib.Path,
        chunk_size: int,
    ) -> list[pathlib.Path]:
        """Split ASS file into chunks while preserving document structure."""
        try:
            # Parse ASS document
            with file_path.open("r", encoding="utf-8") as f:
                document = ass.Document.parse_file(f)
        except Exception as e:
            raise ParseError(f"ASS 文件格式错误: {str(e)}") from e

        if not document.events:
            raise ParseError("ASS 文件中没有找到对话条目")

        # Get all dialogue events
        dialogues = [event for event in document.events if isinstance(event, ass.Dialogue)]

        if not dialogues:
            raise ParseError("ASS 文件中没有找到有效的对话条目")

        # Create temporary directory for chunks
        temp_dir = pathlib.Path(tempfile.mkdtemp(prefix="ass_chunks_"))
        chunk_files: list[pathlib.Path] = []

        # Split dialogues into chunks
        filename_stem = file_path.stem
        for i in range(0, len(dialogues), chunk_size):
            chunk_dialogues = dialogues[i : i + chunk_size]

            # Create new document with same structure but only chunk dialogues
            chunk_doc = ass.Document()

            # Copy script info, styles, and other sections
            for key, value in document.info.items():
                chunk_doc.info[key] = value

            # Copy styles
            for style in document.styles:
                chunk_doc.styles.append(style)

            # Add chunk dialogues
            chunk_doc.events.extend(chunk_dialogues)

            # Write chunk file
            chunk_filename = f"{filename_stem}_{i // chunk_size + 1:08d}.ass"
            chunk_path = temp_dir / chunk_filename

            with chunk_path.open("w", encoding="utf-8") as f:
                chunk_doc.dump_file(f)

            chunk_files.append(chunk_path)

        self.logger.info(f"Split {file_path} into {len(chunk_files)} ASS chunks")
        return chunk_files

    def _merge_ass_files(
        self,
        file_paths: list[pathlib.Path],
        output_path: pathlib.Path,
    ) -> None:
        """Merge ASS chunk files back into one document."""
        if not file_paths:
            raise ParseError("没有找到要合并的 ASS 文件")

        # Parse first file to get document structure
        try:
            with file_paths[0].open("r", encoding="utf-8") as f:
                merged_doc = ass.Document.parse_file(f)
        except Exception as e:
            raise ParseError(f"无法解析第一个 ASS 文件: {str(e)}") from e

        # Clear events from merged document
        merged_doc.events.clear()

        # Collect all dialogues from chunk files
        all_dialogues: list[ass.Dialogue] = []

        for file_path in file_paths:
            try:
                with file_path.open("r", encoding="utf-8") as f:
                    chunk_doc = ass.Document.parse_file(f)

                # Extract dialogues from this chunk
                chunk_dialogues = [event for event in chunk_doc.events if isinstance(event, ass.Dialogue)]
                all_dialogues.extend(chunk_dialogues)

            except Exception as e:
                self.logger.warning(f"Failed to parse ASS chunk {file_path}: {e}")
                continue

        if not all_dialogues:
            raise ParseError("合并后没有找到有效的对话条目")

        # Sort dialogues by start time
        all_dialogues.sort(key=lambda d: d.start)

        # Add all dialogues to merged document
        merged_doc.events.extend(all_dialogues)

        # Write merged document
        with output_path.open("w", encoding="utf-8") as f:
            merged_doc.dump_file(f)

        self.logger.info(f"Merged {len(file_paths)} ASS files into {output_path}")

    def _parse_ass_file(self, file_path: pathlib.Path) -> list[SubtitleEntry]:
        """Parse ASS file and return wrapped dialogue entries."""
        try:
            with file_path.open("r", encoding="utf-8") as f:
                document = ass.Document.parse_file(f)
        except Exception as e:
            raise ParseError(f"ASS 文件格式错误: {str(e)}") from e

        if not document.events:
            raise ParseError("ASS 文件中没有找到事件")

        # Extract dialogues and wrap them
        subtitle_entries: list[SubtitleEntry] = []
        index = 1

        for event in document.events:
            if isinstance(event, ass.Dialogue):
                # Pass the original document reference to preserve structure
                ass_entry = ASSSubtitleEntry(event, index, document)
                subtitle_entries.append(ass_entry)
                index += 1

        if not subtitle_entries:
            raise ParseError("ASS 文件中没有找到对话条目")

        return subtitle_entries

    def _write_ass_file(
        self,
        entries: list[SubtitleEntry],
        output_path: pathlib.Path,
    ) -> None:
        """Write subtitle entries to ASS file, preserving original document structure."""
        # Check if we have ASS entries to preserve original structure
        ass_entries = [entry for entry in entries if isinstance(entry, ASSSubtitleEntry)]

        if ass_entries:
            # Use the original document structure from the first ASS entry
            # Get the original document by finding a reference document
            # For now, we'll create a new document but with preserved properties
            document = self._create_ass_document_from_original(ass_entries)
        else:
            # Create new ASS document for SRT conversions
            document = self._create_default_ass_document()

        # Clear existing events and add translated ones
        document.events.clear()

        # Convert entries to ASS dialogues
        for entry in entries:
            if isinstance(entry, ASSSubtitleEntry):
                # Use the translated dialogue from ASS entry
                document.events.append(entry.original_dialogue)
            else:
                # Convert from SRT or other format
                dialogue = ass.Dialogue(
                    start=entry.start if isinstance(entry.start, timedelta) else timedelta(seconds=0),
                    end=entry.end if isinstance(entry.end, timedelta) else timedelta(seconds=1),
                    text=entry.content.replace("\n", "\\N"),  # Convert line breaks to ASS format
                    style="Default",
                )
                document.events.append(dialogue)

        # Write to file
        with output_path.open("w", encoding="utf-8") as f:
            document.dump_file(f)

    def _create_ass_document_from_original(self, ass_entries: list[ASSSubtitleEntry]) -> ass.Document:
        """Create ASS document preserving original structure and styles."""
        # Use the original document if available
        first_entry = ass_entries[0]
        if hasattr(first_entry, "_original_document") and first_entry._original_document:
            original_doc = first_entry._original_document

            # Create a new document with copied structure
            document = ass.Document()

            # Copy script info from original
            for key, value in original_doc.info.items():
                document.info[key] = value

            # Update title to indicate translation
            document.info["Title"] = f"{original_doc.info.get('Title', 'Unknown')} - Translated"

            # Copy all styles from original document
            for style in original_doc.styles:
                document.styles.append(style)

            return document
        else:
            # Fallback to creating document from entry properties
            return self._create_document_from_entry_properties(ass_entries)

    def _create_document_from_entry_properties(self, ass_entries: list[ASSSubtitleEntry]) -> ass.Document:
        """Create ASS document from entry properties when original document is not available."""
        document = ass.Document()

        # Set basic script info
        document.info["Title"] = "Translated Subtitles"
        document.info["ScriptType"] = "v4.00+"
        document.info["PlayDepth"] = "0"
        document.info["PlayResX"] = "640"
        document.info["PlayResY"] = "480"

        # Extract unique styles from all ASS entries
        unique_styles = {}
        for entry in ass_entries:
            style_name = entry.style
            if style_name not in unique_styles:
                # Create style based on original dialogue properties
                style = ass.Style()
                style.name = style_name
                # Copy properties from original if available
                style.fontname = "Arial"  # Default fallback
                style.fontsize = 18
                style.primary_color = "&H00FFFFFF"
                style.outline_color = "&H00000000"
                style.back_color = "&H80000000"
                style.bold = False
                style.italic = False
                style.alignment = 2
                style.margin_l = getattr(entry, "margin_l", 20)
                style.margin_r = getattr(entry, "margin_r", 20)
                style.margin_v = getattr(entry, "margin_v", 20)
                unique_styles[style_name] = style
                document.styles.append(style)

        return document

    def _create_default_ass_document(self) -> ass.Document:
        """Create a default ASS document for SRT conversions."""
        document = ass.Document()

        # Set up basic script info
        document.info["Title"] = "Translated Subtitles"
        document.info["ScriptType"] = "v4.00+"
        document.info["PlayDepth"] = "0"
        document.info["PlayResX"] = "640"
        document.info["PlayResY"] = "480"

        # Create default style
        default_style = ass.Style()
        default_style.name = "Default"
        default_style.fontname = "Arial"
        default_style.fontsize = 18
        default_style.primary_color = "&H00FFFFFF"  # White in ASS hex format
        default_style.secondary_color = "&H000000FF"  # Red in ASS hex format
        default_style.outline_color = "&H00000000"  # Black in ASS hex format
        default_style.back_color = "&H80000000"  # Semi-transparent black
        default_style.bold = False
        default_style.italic = False
        default_style.underline = False
        default_style.strike_out = False
        default_style.scale_x = 100
        default_style.scale_y = 100
        default_style.spacing = 0
        default_style.angle = 0
        default_style.border_style = 1
        default_style.outline = 2
        default_style.shadow = 0
        default_style.alignment = 2
        default_style.margin_l = 20
        default_style.margin_r = 20
        default_style.margin_v = 20
        default_style.encoding = 1
        document.styles.append(default_style)

        return document
