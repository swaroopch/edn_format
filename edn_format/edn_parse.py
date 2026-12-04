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


class _Parser(object):
    def __init__(self, tokens):
        self._tokens = list(tokens)
        self._pos = 0

    def _peek(self):
        return self._tokens[self._pos] if self._pos < len(self._tokens) else None

    def _advance(self):
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def _expect(self, token_type):
        tok = self._peek()
        if tok is None:
            raise EDNDecodeError('EOF Reached')
        if tok.type != token_type:
            raise EDNDecodeError(tok)
        return self._advance()

    def parse_all(self):
        return self._parse_seq(end_type=None)

    def _parse_seq(self, end_type):
        items = []
        while True:
            tok = self._peek()
            if tok is None:
                if end_type is not None:
                    raise EDNDecodeError('EOF Reached')
                return items
            if tok.type == end_type:
                self._advance()
                return items
            if tok.type == 'DISCARD_TAG':
                self._advance()
                self._parse_expr()
            else:
                items.append(self._parse_expr())

    def _parse_expr(self):
        tok = self._peek()
        while tok is not None and tok.type == 'DISCARD_TAG':
            self._advance()
            self._parse_expr()
            tok = self._peek()
        if tok is None:
            raise EDNDecodeError('EOF Reached')
        if tok.type in _LEAF_TYPES:
            return self._advance().value
        handler = _PREFIX_HANDLERS.get(tok.type)
        if handler is None:
            raise EDNDecodeError(tok)
        return handler(self)

    def _parse_vector(self):
        self._advance()
        return ImmutableList(self._parse_seq('VECTOR_END'))

    def _parse_list(self):
        self._advance()
        return tuple(self._parse_seq('LIST_END'))

    def _parse_set(self):
        self._advance()
        return frozenset(self._parse_seq('MAP_OR_SET_END'))

    def _parse_simple_map(self):
        self._expect('MAP_START')
        terms = self._parse_seq('MAP_OR_SET_END')
        if len(terms) % 2 != 0:
            raise EDNDecodeError('Even number of terms required for map')
        return ImmutableDict((terms[i], terms[i + 1]) for i in range(0, len(terms), 2))

    def _parse_namespaced_map(self):
        ns = self._advance().value
        m = self._parse_simple_map()
        return ImmutableDict(
            (_apply_map_namespace_tag(ns, k), v) for k, v in m.items())

    def _parse_tag(self):
        tag_name = self._advance().value
        return _parse_tagged_element(tag_name, self._parse_expr())

    def _parse_metadata(self):
        self._advance()
        metadata = self._parse_expr()
        value = self._parse_expr()
        return MetadataValue(metadata=metadata, value=value)


_PREFIX_HANDLERS = {
    'VECTOR_START': _Parser._parse_vector,
    'LIST_START': _Parser._parse_list,
    'SET_START': _Parser._parse_set,
    'MAP_START': _Parser._parse_simple_map,
    'MAP_NAMESPACE_TAG': _Parser._parse_namespaced_map,
    'TAG': _Parser._parse_tag,
    'CARET': _Parser._parse_metadata,
}


def parse_all(text, input_encoding='utf-8', debug=False,
              write_ply_tables=True):
    """
    Parse all objects from the text and return a (possibly empty) list.

    ``debug`` and ``write_ply_tables`` are accepted for backwards
    compatibility and ignored.
    """
    if not isinstance(text, unicode):
        text = text.decode(input_encoding)
    return _Parser(lex(text)).parse_all()


def parse(text, **kwargs):
    """
    Parse one object from the text. Return None if the text is empty.

    See parse_all for the accepted arguments.
    """
    expressions = parse_all(text, **kwargs)
    return expressions[0] if expressions else None
