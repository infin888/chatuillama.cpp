from __future__ import annotations

from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.lexers.special import TextLexer


class MarkdownRenderer:
    def __init__(self) -> None:
        self.md = MarkdownIt("commonmark", {"html": False, "linkify": True, "typographer": True})
        self._formatter = HtmlFormatter(style="monokai")

    def render(self, text: str) -> str:
        html = self.md.render(text)
        css = self._formatter.get_style_defs("pre code")
        return f"<style>{css}</style>{html}"

    @staticmethod
    def highlight_code(code: str, language: str = "text") -> str:
        try:
            lexer = get_lexer_by_name(language)
        except Exception:  # noqa: BLE001
            lexer = TextLexer()
        return highlight(code, lexer, HtmlFormatter(style="monokai"))
