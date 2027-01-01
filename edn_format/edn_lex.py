# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function, unicode_literals

import decimal
import fractions
import functools
import re

from .exceptions import EDNDecodeError
from .char import Char

from .compat import unicode, _bytes, unichr


_STRING_ESCAPES = {
    't': '\t',
    'r': '\r',
    'n': '\n',
    '\\': '\\',
    '"': '"',
    'b': '\b',
    'f': '\f',
}

_STRING_ESCAPE_RE = re.compile(
    r'\\(?:u([Dd][89ABab][0-9A-Fa-f]{2})\\u([Dd][C-Fc-f][0-9A-Fa-f]{2})'
    r'|u([0-9A-Fa-f]{4})'
    r'|(.|$))'
    r'|([\ud800-\udfff])',
    re.DOTALL,
)


def decode_escapes(s):
    def decode_match(match):
        hi, lo, bmp, simple, raw_surrogate = match.groups()
        if hi is not None:
            cp = 0x10000 + ((int(hi, 16) - 0xD800) << 10) + (int(lo, 16) - 0xDC00)
            return unichr(cp)
        if bmp is not None:
            cp = int(bmp, 16)
            if 0xD800 <= cp <= 0xDFFF:
                raise EDNDecodeError('Lone surrogate in string: \\u{}'.format(bmp))
            return unichr(cp)
        if raw_surrogate is not None:
            raise EDNDecodeError('Lone surrogate in string: \\u{0:04x}'.format(ord(raw_surrogate)))
        if simple in _STRING_ESCAPES:
            return _STRING_ESCAPES[simple]
        raise EDNDecodeError('Unsupported escape character: \\{}'.format(simple))

    return _STRING_ESCAPE_RE.sub(decode_match, s)


@functools.total_ordering
class BaseEdnType(object):
    def __init__(self, name):
        self._name = unicode(name)
        self._type = BaseEdnType

    @property
    def name(self):
        return self._name

    @property
    def type(self):
        return self._type

    def __eq__(self, other):
        if not isinstance(other, self.__class__):
            return False
        return self.__dict__ == other.__dict__

    def __ne__(self, other):
        return not self.__eq__(other)

    def __repr__(self):
        return '{}({})'.format(self.__class__.__name__, self._name)

    def __hash__(self):
        return hash((self._type.__name__, self._name))

    def __lt__(self, other):
        if not isinstance(other, BaseEdnType):
            return NotImplemented
        return (self._type.__name__, self._name) < (
            other._type.__name__,
            other._name,
        )


class Keyword(BaseEdnType):
    def __init__(self, name):
        super(Keyword, self).__init__(name)
        self._type = Keyword

    def __str__(self):
        return ':{}'.format(self.name)

    @property
    def namespace(self):
        """
        Return the keyword's namespace. This may be ``None``.
        """
        if "/" in self.name:
            return self.name.split("/", 1)[0]

    def with_namespace(self, ns):
        """
        Return a new keyword with the given namespace. Use ``None`` or an empty
        string to remove it:

            >>> Keyword("foo/a").with_namespace("bar")
            Keyword("bar/a")

            >>> Keyword("a").with_namespace("bar")
            Keyword("bar/a")

            >>> Keyword("a/b").with_namespace(None)
            Keyword("b")
        """
        name = self.name
        if "/" in name:
            name = name.split("/", 1)[1]

        if not ns:
            return self.__class__(name)

        return self.__class__("%s/%s" % (ns, name))


class Symbol(BaseEdnType):
    def __init__(self, name):
        super(Symbol, self).__init__(name)
        self._type = Symbol

    def __str__(self):
        return self._name


class MetadataValue(object):
    """An EDN value annotated with metadata, serialized as ``^{metadata} value``."""

    __slots__ = ('metadata', 'value')

    def __init__(self, metadata, value):
        self.metadata = metadata
        self.value = value

    def __eq__(self, other):
        if not isinstance(other, MetadataValue):
            return other == self.value
        return self.value == other.value

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self.value)

    def __repr__(self):
        return '{}({!r}, {!r})'.format(self.__class__.__name__, self.metadata, self.value)


tokens = (
    'WHITESPACE',
    'CHAR',
    'STRING',
    'INTEGER',
    'HEX_INTEGER',
    'FLOAT',
    'SYMBOLIC_VALUE',
    'RATIO',
    'SYMBOL',
    'KEYWORD',
    'VECTOR_START',
    'VECTOR_END',
    'LIST_START',
    'LIST_END',
    'MAP_START',
    'SET_START',
    'MAP_OR_SET_END',
    'TAG',
    'DISCARD_TAG',
    'MAP_NAMESPACE_TAG',
    'CARET',
)

PARTS = {}
PARTS["non_nums"] = r"\w.*+!\-_?$%&=:#<>@"
PARTS["all"] = PARTS["non_nums"] + r"\d"
PARTS["first"] = r"\w*!_?$%&=<>@"
PARTS["special"] = r"\-+."
PARTS["start"] = (
    r"(?:(?!\d)[{first}]|[{special}](?!\d))"
).format(**PARTS)

# Valid EDN token terminators: EOF, whitespace/comma, comment, brackets, quote, metadata, char.
_TOKEN_BOUNDARY = r'(?=$|[\s,\[\](){}";^\\])'
# Numbers also terminate at dispatch `#` (matching Clojure's readNumber vs readToken).
_NUMBER_BOUNDARY = r'(?=$|[\s,\[\](){}";^\\#])'

SYMBOL = (
    r"(?:{start}[{all}]*\/[{all}]+|\/|{start}[{all}]*)"
).format(**PARTS) + _TOKEN_BOUNDARY
KEYWORD = r":(?:[{all}]+\/[{all}]+|[{all}]+)".format(**PARTS) + _TOKEN_BOUNDARY
# https://github.com/edn-format/edn/issues/30#issuecomment-8540641
TAG = r"#[a-zA-Z](?:[{all}]*\/[{all}]+|[{all}]*)".format(**PARTS) + _TOKEN_BOUNDARY
# https://clojure.org/reference/reader#_maps
MAP_NAMESPACE_TAG = r"#:[{all}]+".format(**PARTS) + _TOKEN_BOUNDARY

_SYMBOLIC_VALUES = {
    "##Inf": float("inf"),
    "##-Inf": float("-inf"),
    "##NaN": float("nan"),
}

_WHITESPACE_CHARS = {
    r"\newline": Char("\n"),
    r"\return": Char("\r"),
    r"\space": Char(" "),
    r"\tab": Char("\t"),
}

_SPECIAL_SYMBOLS = {
    "nil": None,
    "true": True,
    "false": False,
}


class LexToken(object):
    __slots__ = ('type', 'value', 'lineno', 'lexpos')

    def __init__(self, token_type, value, lineno, lexpos):
        self.type = token_type
        self.value = value
        self.lineno = lineno
        self.lexpos = lexpos

    def __repr__(self):
        return 'LexToken({},{!r},{},{})'.format(
            self.type, self.value, self.lineno, self.lexpos)


def _convert_char(value):
    return Char(value[1] if len(value) == 2
                else _bytes(value).decode('raw_unicode_escape'))


def _convert_float(value):
    if value.endswith('M'):
        return decimal.Decimal(value[:-1])
    return float(value)


def _convert_ratio(value):
    numerator, denominator = value.split("/", 1)
    return fractions.Fraction(int(numerator), int(denominator))


def _convert_integer(value):
    return int(value[:-1] if value.endswith('N') else value)


def _convert_symbol(value):
    if value in _SPECIAL_SYMBOLS:
        return _SPECIAL_SYMBOLS[value]
    return Symbol(value)


_CONVERTERS = {
    'SYMBOLIC_VALUE': _SYMBOLIC_VALUES.__getitem__,
    'WHITESPACE': _WHITESPACE_CHARS.__getitem__,
    'CHAR': _convert_char,
    'STRING': lambda v: decode_escapes(v[1:-1]),
    'FLOAT': _convert_float,
    'RATIO': _convert_ratio,
    'INTEGER': _convert_integer,
    'HEX_INTEGER': lambda v: int(v, 16),
    'DISCARD_TAG': lambda v: v[1:],
    'TAG': lambda v: v[1:],
    'MAP_NAMESPACE_TAG': lambda v: v[2:],
    'KEYWORD': lambda v: Keyword(v[1:]),
    'SYMBOL': _convert_symbol,
}

# Order is significant: more specific patterns (e.g. FLOAT vs RATIO vs INTEGER,
# WHITESPACE vs CHAR, DISCARD_TAG/MAP_NAMESPACE_TAG/SYMBOLIC_VALUE vs TAG) come first.
_TOKEN_SPECS = (
    ('IGNORE', r'[ \t\r\n,]+|;[^\n]*'),
    ('SYMBOLIC_VALUE', r'##(?:-Inf|Inf|NaN)' + _TOKEN_BOUNDARY),
    ('WHITESPACE', r'\\(?:newline|return|space|tab)' + _TOKEN_BOUNDARY),
    ('CHAR', r'(?:\\u[0-9A-Fa-f]{4}|\\[!-~\w])' + _TOKEN_BOUNDARY),
    ('STRING', r'"[^"\\]*(?:\\.[^"\\]*)*"'),
    ('FLOAT', r'[+-]?\d+(?:(?:\.\d+(?:[eE][+-]?\d+)?|[eE][+-]?\d+)M?|M)' + _NUMBER_BOUNDARY),
    ('RATIO', r'-?\d+/\d+' + _NUMBER_BOUNDARY),
    ('INTEGER', r'[+-]?(?:0(?!x)|[1-9]\d*)N?' + _NUMBER_BOUNDARY),
    ('HEX_INTEGER', r'[+-]?0x[0-9A-Fa-f]+' + _NUMBER_BOUNDARY),
    ('DISCARD_TAG', r'#_'),
    ('TAG', TAG),
    ('MAP_NAMESPACE_TAG', MAP_NAMESPACE_TAG),
    ('KEYWORD', KEYWORD),
    ('SYMBOL', SYMBOL),
    ('SET_START', r'#\{'),
    ('VECTOR_START', r'\['),
    ('VECTOR_END', r'\]'),
    ('LIST_START', r'\('),
    ('LIST_END', r'\)'),
    ('MAP_START', r'\{'),
    ('MAP_OR_SET_END', r'\}'),
    ('CARET', r'\^'),
)

_MASTER_RE = re.compile(
    '|'.join('(?P<{}>{})'.format(name, pat) for name, pat in _TOKEN_SPECS),
    re.UNICODE,
)


class _Lexer(object):
    def __init__(self, text=None):
        self._text = ''
        self._pos = 0
        self._lineno = 1
        if text is not None:
            self.input(text)

    def input(self, text):
        self._text = text
        self._pos = 0
        self._lineno = 1

    def token(self):
        text = self._text
        length = len(text)
        while self._pos < length:
            match = _MASTER_RE.match(text, self._pos)
            if match is None:
                pos = self._pos
                raise EDNDecodeError(
                    "Illegal character '{c}' with lexpos {p} in the area of ...{a}...".format(
                        c=text[pos], p=pos, a=text[pos:pos + 100]))
            kind = match.lastgroup
            raw = match.group()
            start = self._pos
            lineno = self._lineno
            self._pos = match.end()
            if '\n' in raw:
                self._lineno += raw.count('\n')
            if kind == 'IGNORE':
                continue
            convert = _CONVERTERS.get(kind)
            value = convert(raw) if convert is not None else raw
            return LexToken(kind, value, lineno, start)
        return None

    def __iter__(self):
        while True:
            tok = self.token()
            if tok is None:
                return
            yield tok


def lex(text=None):
    return _Lexer(text)
