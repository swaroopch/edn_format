# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function, unicode_literals

from .edn_lex import Keyword, MetadataValue
from .immutable_dict import ImmutableDict
from .immutable_list import ImmutableList


def _to_hashable(obj):
    if isinstance(obj, MetadataValue):
        return _to_hashable(obj.value)
    if isinstance(obj, Keyword):
        return obj.name
    if isinstance(obj, tuple):
        return tuple(_to_hashable(v) for v in obj)
    if isinstance(obj, frozenset):
        return frozenset(_to_hashable(v) for v in obj)
    return obj


def to_python(obj):
    """
    Recursively convert parsed EDN objects into plain Python containers and
    strings.

    Converts ``ImmutableDict`` to ``dict``, ``ImmutableList`` to ``list``,
    ``frozenset`` to ``set``, ``Keyword`` to ``str`` (using ``keyword.name``),
    and unwraps ``MetadataValue``. Compound map keys and set elements (such as
    ``ImmutableDict`` or ``ImmutableList``) remain hashable so valid EDN does
    not raise ``TypeError``.

    Note that converting keywords to strings is lossy when a map contains both
    a keyword and a string with the same name (e.g. ``{:a 1 "a" 2}``), in which
    case the last key wins.
    """
    if isinstance(obj, MetadataValue):
        return to_python(obj.value)
    if isinstance(obj, (ImmutableDict, dict)):
        return {_to_hashable(k): to_python(v) for k, v in obj.items()}
    if isinstance(obj, (ImmutableList, list)):
        return [to_python(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(to_python(v) for v in obj)
    if isinstance(obj, (frozenset, set)):
        return {_to_hashable(v) for v in obj}
    if isinstance(obj, Keyword):
        return obj.name
    return obj
