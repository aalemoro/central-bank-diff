"""Sentence-level diffs between consecutive central-bank policy statements."""

from .diff import Change, diff_statements, similarity
from .sentences import split_sentences

__version__ = "0.0.1"

__all__ = ["Change", "diff_statements", "similarity", "split_sentences", "__version__"]
