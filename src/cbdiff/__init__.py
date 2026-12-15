"""Sentence-level diffs between consecutive central-bank policy statements."""

__version__ = "0.1.0"

from .diff import Change, Span, diff_statements, diff_words, similarity  # noqa: E402
from .sentences import split_sentences  # noqa: E402

__all__ = ["Change", "Span", "diff_statements", "diff_words", "similarity", "split_sentences", "__version__"]
