"""Context analyzer service for extracting story information from subtitle files."""

from __future__ import annotations

import logging
import pathlib
import re
from typing import final

from ..core.exceptions import ParseError
from ..core.protocols import FileService


@final
class ContextAnalyzer:
    """Service for analyzing subtitle content to extract story context."""

    def __init__(
        self,
        file_service: FileService,
        logger: logging.Logger | None = None,
    ) -> None:
        """Initialize context analyzer."""
        self.file_service = file_service
        self.logger = logger or logging.getLogger(self.__class__.__name__)

        # Define multilingual noise patterns
        self._noise_patterns = {
            "sound_effects": [
                r"\[.*?\]",  # [sound effects], [音效], [효과음]
                r"\(.*?\)",  # (background noise), (背景音), (배경음)
                r"♪.*?♪",  # music symbols
                r"[♫♪♬♩♭♮♯]",  # musical notes
                r"\*.*?\*",  # *sound*, *音效*
            ],
            "chinese_fillers": [
                r"\b(啊|呃|嗯|哦|额|呵|哈|咦|哎|唉|嘿|喂|诶|咳|嘛|呀|吧|呢|哪|的话)\b",
                r"\b(那个|这个|就是|然后|所以|不过|但是|可是|而且|还有|另外|反正|总之)\b",
                r"\b(嗯嗯|啊啊|哈哈|呵呵|哎呀|我的天|天哪|我去)\b",
            ],
            "english_fillers": [
                r"\b(um|uh|er|ah|oh|well|like|you know|i mean|actually|basically|literally)\b",
                r"\b(hmm|hm|mhm|yeah|yep|nah|nope|wow|whoa|geez|gosh)\b",
                r"\b(so|and|but|or|however|therefore|moreover|furthermore)\b",
            ],
            "japanese_fillers": [
                r"\b(あの|えっと|まあ|そう|はい|ええ|うん|ほら|それで|だから|でも|しかし)\b",
                r"\b(あー|えー|うー|おー|へー|そっか|なるほど|そうですね)\b",
                r"\b(ちょっと|やっぱり|なんか|けど|だって|というか)\b",
            ],
            "korean_fillers": [
                r"\b(음|어|아|그|네|예|응|맞아|그래|그러니까|그런데|근데|하지만)\b",
                r"\b(아무튼|어쨌든|뭔가|좀|막|진짜|정말|완전|약간)\b",
                r"\b(아니|뭐|그냥|이제|또|다시|역시|그럼)\b",
            ],
            "french_fillers": [
                r"\b(euh|ben|bon|alors|donc|enfin|quoi|hein|tu vois|tu sais)\b",
                r"\b(ah|oh|eh|bah|pff|hmm|voilà|c\'est ça|exactement)\b",
                r"\b(et puis|du coup|en fait|en plus|par contre|cependant)\b",
            ],
            "german_fillers": [
                r"\b(äh|ähm|eh|na|ja|nein|also|halt|eben|eigentlich|irgendwie)\b",
                r"\b(ach so|genau|richtig|stimmt|klar|okay|gut|schön)\b",
                r"\b(aber|und|oder|doch|jedoch|trotzdem|außerdem)\b",
            ],
            "spanish_fillers": [
                r"\b(eh|este|pues|bueno|entonces|o sea|claro|vale|sí|no)\b",
                r"\b(ah|oh|ay|uy|vaya|madre mía|dios mío)\b",
                r"\b(pero|y|o|sin embargo|además|por tanto|así que)\b",
            ],
            "general_patterns": [
                r"\.{3,}",  # multiple dots
                r"-{2,}",  # multiple dashes
                r"\s+",  # multiple spaces
                r"^[\s\-–—]*$",  # lines with only whitespace/dashes
            ],
        }

    def analyze_subtitle_file(self, file_path: pathlib.Path) -> str:
        """Analyze subtitle file and extract clean story context."""
        try:
            self.logger.info(f"Analyzing subtitle file for story context: {file_path}")

            # Parse subtitle file
            entries = self.file_service.parse_subtitle_file(file_path)

            if not entries:
                self.logger.warning("No subtitle entries found for analysis")
                return ""

            # Extract and clean dialogue content
            cleaned_dialogue = self._extract_clean_dialogue(entries)

            if not cleaned_dialogue:
                self.logger.warning("No meaningful dialogue content found after cleaning")
                return ""

            # Generate concise story context
            story_context = self._generate_concise_context(cleaned_dialogue)

            self.logger.info(f"Generated story context with {len(story_context)} characters")
            return story_context

        except Exception as e:
            self.logger.error(f"Failed to analyze subtitle file {file_path}: {e}")
            raise ParseError(
                f"分析字幕文件失败: {str(e)}",
                file_path=str(file_path),
                cause=e,
            ) from e

    def _extract_clean_dialogue(self, entries) -> list[str]:
        """Extract and clean dialogue content from subtitle entries."""
        cleaned_lines = []

        for entry in entries:
            if not entry.content.strip():
                continue

            # Clean the text
            clean_text = self._clean_multilingual_text(entry.content)

            # Skip if text becomes too short after cleaning
            if len(clean_text.strip()) < 3:
                continue

            # Skip if text is mostly punctuation
            if len(re.sub(r"[^\w\s]", "", clean_text)) < 2:
                continue

            cleaned_lines.append(clean_text.strip())

        return cleaned_lines

    def _clean_multilingual_text(self, text: str) -> str:
        """Clean text by removing multilingual noise, sound effects, and filler words."""
        cleaned = text

        # Apply all noise removal patterns
        for category, patterns in self._noise_patterns.items():
            for pattern in patterns:
                cleaned = re.sub(pattern, " ", cleaned, flags=re.IGNORECASE)

        # Remove extra whitespace
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

        # Remove lines that are just punctuation or very short
        if len(cleaned) < 3 or cleaned.isspace():
            return ""

        return cleaned

    def _generate_concise_context(self, dialogue_lines: list[str]) -> str:
        """Generate concise story context from cleaned dialogue."""
        if not dialogue_lines:
            return ""

        total_lines = len(dialogue_lines)

        # Sample fewer lines to keep context concise
        sample_size = min(12, total_lines // 4)  # Even smaller sample for conciseness

        # Take samples from different parts
        beginning = dialogue_lines[:sample_size]
        middle_start = max(sample_size, total_lines // 2 - sample_size // 2)
        middle = dialogue_lines[middle_start : middle_start + sample_size]
        end = dialogue_lines[-sample_size:] if total_lines > sample_size * 2 else []

        # Create compact context
        context_parts = []

        if beginning:
            context_parts.append("开头: " + " | ".join(beginning[:6]))

        if middle and len(middle) > 0:
            context_parts.append("中段: " + " | ".join(middle[:5]))

        if end and len(end) > 0:
            context_parts.append("结尾: " + " | ".join(end[:5]))

        # Detect content type and language
        content_type = self._detect_content_type(dialogue_lines)
        detected_language = self._detect_primary_language(dialogue_lines)

        # Create very concise context
        context = f"""故事背景({total_lines}条字幕):
类型: {content_type}
主要语言: {detected_language}
关键对话: {" / ".join(context_parts)}

翻译要点: 保持语调一致性,专有名词统一,考虑文化背景差异。"""

        # Limit total context length
        if len(context) > 600:
            context = context[:600] + "..."

        return context

    def _detect_content_type(self, dialogue_lines: list[str]) -> str:
        """Detect content type from dialogue patterns."""
        sample_text = " ".join(dialogue_lines[:30]).lower()

        # Multi-language keyword detection
        keywords = {
            "纪录片/访谈": ["interview", "采访", "記者", "기자", "journaliste", "entrevista", "インタビュー"],
            "新闻节目": ["news", "新闻", "ニュース", "뉴스", "nouvelles", "noticias", "breaking"],
            "教育内容": ["teacher", "老师", "先生", "선생님", "professeur", "profesor", "教学", "学习"],
            "影视剧": ["love", "家", "friend", "学校", "会社", "사랑", "amour", "amor", "家族"],
        }

        for content_type, words in keywords.items():
            if any(word in sample_text for word in words):
                return content_type

        return "影视剧"

    def _detect_primary_language(self, dialogue_lines: list[str]) -> str:
        """Detect the primary language of the content."""
        sample_text = " ".join(dialogue_lines[:20])

        # Language detection based on character patterns
        if re.search(r"[\u4e00-\u9fff]", sample_text):
            if re.search(r"[\u3040-\u309f\u30a0-\u30ff]", sample_text):
                return "日语"
            else:
                return "中文"
        elif re.search(r"[\u3040-\u309f\u30a0-\u30ff]", sample_text):
            return "日语"
        elif re.search(r"[\uac00-\ud7af]", sample_text):
            return "韩语"
        elif re.search(r"[àâäçéèêëïîôöùûüÿñ]", sample_text, re.IGNORECASE):
            return "法语"
        elif re.search(r"[äöüß]", sample_text, re.IGNORECASE):
            return "德语"
        elif re.search(r"[ñáéíóúü]", sample_text, re.IGNORECASE):
            return "西班牙语"
        elif re.search(r"[a-zA-Z]", sample_text):
            return "英语"
        else:
            return "未知语言"
