"""Sentence-level diffs between consecutive central-bank policy statements."""

__version__ = "0.0.1"

from .diff import Change, diff_statements, similarity  # noqa: E402
from .sentences import split_sentences  # noqa: E402

__all__ = ["Change", "diff_statements", "similarity", "split_sentences", "__version__"]
