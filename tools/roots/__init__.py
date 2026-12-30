"""Offline root-analysis, etymology, inflection, and word-family module."""
from .family import families
from .inflect import (
    analyze_relaxed,
    build_builtins_inflections,
    build_gre_inflections,
    inflect_desc,
)
from .segment import BASE, analyze, clean_mean, describe, etym_text, evidenced, strip_acc

__all__ = [
    'BASE',
    'analyze',
    'analyze_relaxed',
    'build_builtins_inflections',
    'build_gre_inflections',
    'clean_mean',
    'describe',
    'etym_text',
    'evidenced',
    'families',
    'inflect_desc',
    'strip_acc',
]
