# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import uuid

import pyrfc3339

from .edn_lex import lex, Keyword, MetadataValue
from .exceptions import EDNDecodeError
from .immutable_dict import ImmutableDict
from .immutable_list import ImmutableList
from .compat import basestring, unicode

_serializers = {}

_LEAF_TYPES = frozenset((
    'CHAR',
    'STRING',
    'HEX_INTEGER',
    'INTEGER',
    'FLOAT',
    'SYMBOLIC_VALUE',
    'KEYWORD',
    'SYMBOL',
    'RATIO',
    'WHITESPACE',
))


class TaggedElement(object):
    def __str__(self):
        raise NotImplementedError("To be implemented by derived classes")


def add_tag(tag_name, tag_fn_or_class):
    """
    Add a custom tag handler.
    """
    assert isinstance(tag_name, basestring)
    _serializers[tag_name] = tag_fn_or_class


def remove_tag(tag_name):
    """
    Remove a custom tag handler.
    """
    assert isinstance(tag_name, basestring)
    del _serializers[tag_name]


def tag(tag_name):
    """
    Decorator for a function or a class to use as a tagged element.

    Example:

        @tag("dog")
        def parse_dog(name):
            return {
                "kind": "dog",
                "name": name,
                "message": "woof-woof",
            }

        parse("#dog \"Max\"")
        # => {"kind": "dog", "name": "Max", "message": "woof-woof"}
    """
    def _tag_decorator(fn_or_cls):
        _serializers[tag_name] = fn_or_cls
        return fn_or_cls
    return _tag_decorator


def _apply_map_namespace_tag(ns, k):
    """Apply a namespace tag on a map key."""
    if not isinstance(k, Keyword):
        return k
    if k.namespace:
        # https://clojure.org/reference/reader#_maps
        return k.with_namespace(None) if k.namespace == "_" else k
    return k.with_namespace(ns)


def _parse_inst(element):
    length = len(element)
    hyphens_count = element.count('-')
    if length == 10 and hyphens_count == 2:
        return datetime.datetime.strptime(element, '%Y-%m-%d').date()
    if length == 7 and hyphens_count == 1:
        return datetime.datetime.strptime(element, '%Y-%m').date()
    if length == 4 and hyphens_count == 0:
        return datetime.datetime.strptime(element, '%Y').date()
    return pyrfc3339.parse(element)


def _parse_tagged_element(tag_name, element):
    if tag_name == 'inst':
        return _parse_inst(element)
    if tag_name == 'uuid':
        return uuid.UUID(element)
    if tag_name in _serializers:
        return _serializers[tag_name](element)
    raise NotImplementedError(
        u"Don't know how to handle tag ImmutableDict({})".format(tag_name))


_OPEN_CONTAINERS = {
    'VECTOR_START': ('VECTOR', 'VECTOR_END'),
    'LIST_START': ('LIST', 'LIST_END'),
    'SET_START': ('SET', 'MAP_OR_SET_END'),
    'MAP_START': ('MAP', 'MAP_OR_SET_END'),
}

_CLOSE_TYPES = frozenset(('VECTOR_END', 'LIST_END', 'MAP_OR_SET_END'))


def _check_unique(items, error_prefix):
    seen = set()
    for item in items:
        if item in seen:
            raise EDNDecodeError('{}: {}'.format(error_prefix, item))
        seen.add(item)


def _build_container(kind, items, extra, strict=False):
    if kind == 'VECTOR':
        return ImmutableList(items)
    if kind == 'LIST':
        return tuple(items)
    if kind == 'SET':
        if strict:
            _check_unique(items, 'Duplicate set element')
        return frozenset(items)
    if len(items) % 2 != 0:
        raise EDNDecodeError('Even number of terms required for map')
    pairs = [(items[i], items[i + 1]) for i in range(0, len(items), 2)]
    if extra is not None:
        pairs = [(_apply_map_namespace_tag(extra, k), v) for k, v in pairs]
    if strict:
        _check_unique((k for k, _ in pairs), 'Duplicate key')
    return ImmutableDict(pairs)


def _deliver(frames, val):
    while True:
        top = frames[-1]
        kind = top[0]
        if kind == 'DISCARD':
            frames.pop()
            return
        if kind == 'TAG':
            frames.pop()
            val = _parse_tagged_element(top[1], val)
        elif kind == 'META_KEY':
            frames[-1] = ('META_VAL', val)
            return
        elif kind == 'META_VAL':
            frames.pop()
            val = MetadataValue(metadata=top[1], value=val)
        else:
            top[2].append(val)
            return


def _close_container(tok, frames, strict=False):
    top = frames[-1]
    if len(top) < 3 or top[1] != tok.type:
        raise EDNDecodeError(tok)
    kind, _, items, extra = frames.pop()
    _deliver(frames, _build_container(kind, items, extra, strict=strict))


class _Parser(object):
    def __init__(self, tokens, strict=False):
        self._tokens = list(tokens)
        self._pos = 0
        self._strict = strict

    def _advance(self):
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def _expect(self, token_type):
        if self._pos >= len(self._tokens):
            raise EDNDecodeError('EOF Reached')
        tok = self._tokens[self._pos]
        if tok.type != token_type:
            raise EDNDecodeError(tok)
        return self._advance()

    def parse_all(self):
        frames = [('TOP', None, [], None)]
        while self._pos < len(self._tokens):
            self._step(self._advance(), frames)
        if len(frames) != 1:
            raise EDNDecodeError('EOF Reached')
        return frames[0][2]

    def _step(self, tok, frames):
        ttype = tok.type
        if ttype in _LEAF_TYPES:
            _deliver(frames, tok.value)
        elif ttype in _OPEN_CONTAINERS:
            kind, end_type = _OPEN_CONTAINERS[ttype]
            frames.append((kind, end_type, [], None))
        elif ttype in _CLOSE_TYPES:
            _close_container(tok, frames, strict=self._strict)
        elif ttype == 'DISCARD_TAG':
            frames.append(('DISCARD',))
        elif ttype == 'TAG':
            frames.append(('TAG', tok.value))
        elif ttype == 'CARET':
            frames.append(('META_KEY',))
        elif ttype == 'MAP_NAMESPACE_TAG':
            self._expect('MAP_START')
            frames.append(('MAP', 'MAP_OR_SET_END', [], tok.value))
        else:
            raise EDNDecodeError(tok)


def parse_all(text, input_encoding='utf-8', debug=False,
              write_ply_tables=True, strict=False):
    """
    Parse all objects from the text and return a (possibly empty) list.

    If ``strict`` is true, duplicate keys in maps and duplicate elements in
    sets raise ``EDNDecodeError``.

    ``debug`` and ``write_ply_tables`` are accepted for backwards
    compatibility and ignored.
    """
    if not isinstance(text, unicode):
        text = text.decode(input_encoding)
    return _Parser(lex(text), strict=strict).parse_all()


def parse(text, **kwargs):
    """
    Parse one object from the text. Return None if the text is empty.

    See parse_all for the accepted arguments.
    """
    expressions = parse_all(text, **kwargs)
    return expressions[0] if expressions else None
