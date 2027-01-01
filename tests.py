# -*- coding: utf-8 -*-
# TODO: Tests pass on Python 3.6, Disabled to not break tests on 2.7 :-(
# from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import fractions
import os
import random
import subprocess
import sys
import unittest
from collections import OrderedDict
from uuid import uuid4, UUID

import pytz

from edn_format import edn_dump, edn_lex, edn_parse, \
    loads, dumps, to_python, Keyword, Symbol, ImmutableDict, ImmutableList, Char, \
    MetadataValue, TaggedElement, add_tag, remove_tag, tag, \
    EDNDecodeError
from edn_format.compat import _PY3, unicode


class ConsoleTest(unittest.TestCase):
    def test_dumping(self):
        is_exception = False
        try:
            loads("[1 true nil]")
        except AttributeError:
            is_exception = True
        self.assertFalse(is_exception)


class KeywordTest(unittest.TestCase):
    def test_name(self):
        for name in ("foo", "a/b", "a/b/c", "a:::::::b"):
            self.assertEqual(name, Keyword(name).name)

    def test_namespace(self):
        self.assertIsNone(Keyword("foo").namespace)
        self.assertEqual("a", Keyword("a/b").namespace)
        self.assertEqual("a", Keyword("a/b/d").namespace)

    def test_with_namespace(self):
        for (expected, keyword, namespace) in (
            ("k", "k", None),
            ("k", "n/k", None),
            ("n/k", "k", "n"),
            ("n/k", "x/k", "n"),
            ("n/a/b/c", "x/a/b/c", "n"),
        ):
            self.assertEqual(Keyword(expected),
                             Keyword(keyword).with_namespace(namespace))


class EdnTest(unittest.TestCase):
    def check_lex(self, expected_output, actual_input):
        self.assertEqual(expected_output, str(list(edn_lex.lex(actual_input))))

    def test_lexer(self):
        self.check_lex("[LexToken(SYMBOL,None,1,0)]",
                       "nil")
        self.check_lex("[LexToken(SYMBOL,True,1,0)]",
                       "true")
        self.check_lex("[LexToken(INTEGER,123,1,0)]",
                       "123")
        self.check_lex("[LexToken(HEX_INTEGER,1,1,0)]",
                       "0x1")
        self.check_lex(
            "[LexToken(INTEGER,456,1,0), " +
            "LexToken(SYMBOL,None,1,4), " +
            "LexToken(SYMBOL,False,1,8)]",
            "456 nil false")
        self.check_lex("[LexToken(CHAR,'c',1,0)]" if _PY3 else "[LexToken(CHAR,u'c',1,0)]",
                       r"\c")
        self.check_lex("[LexToken(KEYWORD,Keyword(abc),1,0)]",
                       r":abc")
        self.check_lex("[LexToken(KEYWORD,Keyword(+),1,0)]",
                       r":+")
        self.check_lex("[]",
                       "; a comment")
        self.check_lex("[LexToken(KEYWORD,Keyword(abc),1,0)]",
                       ":abc ; a comment")
        self.check_lex("[LexToken(TAG,'inst',1,0), " +
                       "LexToken(STRING,'1985-04-12T23:20:50.52Z',1,6)]",
                       '#inst "1985-04-12T23:20:50.52Z"')
        self.check_lex("[LexToken(SYMBOL,Symbol(abc),1,0)]",
                       "abc")
        self.check_lex("[LexToken(SYMBOL,Symbol(?abc),1,0)]",
                       "?abc")
        self.check_lex("[LexToken(SYMBOL,Symbol(/),1,0)]",
                       "/")
        self.check_lex("[LexToken(SYMBOL,Symbol(prefix/name),1,0)]",
                       "prefix/name")
        self.check_lex("[LexToken(SYMBOL,Symbol(true.),1,0)]",
                       "true.")
        self.check_lex("[LexToken(SYMBOL,Symbol(nil.),1,0)]",
                       "nil.")
        self.check_lex("[LexToken(SYMBOL,Symbol($:ABC?),1,0)]",
                       "$:ABC?")
        self.check_lex("[LexToken(MAP_START,'{',1,0), "
                       "LexToken(KEYWORD,Keyword(a),1,2), "
                       "LexToken(SYMBOL,False,1,5), "
                       "LexToken(KEYWORD,Keyword(b),1,12), "
                       "LexToken(SYMBOL,False,1,15), "
                       "LexToken(MAP_OR_SET_END,'}',1,21)]",
                       "{ :a false, :b false }")

        self.check_lex("[LexToken(RATIO,Fraction(2, 3),1,0)]",
                       "2/3")
        self.check_lex("[LexToken(MAP_NAMESPACE_TAG,'a',1,0), "
                       "LexToken(MAP_START,'{',1,3), "
                       "LexToken(MAP_OR_SET_END,'}',1,4)]",
                       "#:a{}")
        self.check_lex("[LexToken(CARET,'^',1,0), "
                       "LexToken(MAP_START,'{',1,1), "
                       "LexToken(MAP_OR_SET_END,'}',1,2), "
                       "LexToken(VECTOR_START,'[',1,4), "
                       "LexToken(INTEGER,1,1,5), "
                       "LexToken(VECTOR_END,']',1,6)]",
                       "^{} [1]")

    def check_parse(self, expected_output, actual_input):
        self.assertEqual(expected_output, edn_parse.parse(actual_input),
                         actual_input)

    def check_parse_all(self, expected_output, actual_input):
        self.assertEqual(expected_output, edn_parse.parse_all(actual_input),
                         actual_input)

    def check_dumps(self, expected_output, actual_input, **kw):
        self.assertEqual(expected_output, dumps(actual_input, **kw))

    def test_parser_single_expressions(self):
        for expected, edn_string in (
            (1, "1"),
            (16768115, "0xFFDC73"),
            (Symbol("xFF"), "xFF"),
            (Symbol("a*b"), 'a*b'),
            ("ab", '"ab"'),
            ('a"b', r'"a\"b"'),
            ("blah\n", '"blah\n"'),
            ([1, 2, 3], "[1 2 3]"),
            ({1, 2, 3}, "#{1 2 3}"),
            ([1, True, None], "[1 true nil]"),
            (Char("c"), r"\c"),
            (Char("\n"), r"\newline"),
            (Char(u"Σ"), u"\\Σ"),
            (Char(u"λ"), r"\u03bB"),
            (Keyword("abc"), ":abc"),
            ([Keyword("abc"), 1, True, None], "[:abc 1 true nil]"),
            ((Keyword("abc"), 1, True, None), "(:abc 1 true nil)"),
            (tuple(), "()"),
            (set(), "#{}"),
            ({}, "{}"),
            ([], "[]"),
            ({"a": [1, 2, 3]}, '{"a" [1 2 3]}'),
            (datetime.datetime(2012, 12, 22, 19, 40, 18, 0, tzinfo=pytz.utc),
                '#inst "2012-12-22T19:40:18Z"'),
            (datetime.date(2011, 10, 9),
                '#inst "2011-10-09"'),
            ("|", "\"|\""),
            ("%", "\"%\""),
            (['bl"ah'], r"""["bl\"ah"]"""),
            ("blah\n", '"blah\n"'),
            ('"', r'"\""'),
            ('\\', r'"\\"'),
            (["abc", "123"], '["abc", "123"]'),
            ({"key": "value"}, '{"key" "value"}'),
            (frozenset({ImmutableList([u"ab", u"cd"]), ImmutableList([u"ef"])}),
                '#{["ab", "cd"], ["ef"]}'),
            (fractions.Fraction(2, 3), "2/3"),
            ((2, Symbol('/'), 3), "(2 / 3)"),

            ({}, "#:foo{}"),
            ({"a": "b"}, "#:foo{\"a\" \"b\"}"),
            ({Keyword("k"): 42}, "#:foo{:_/k 42}"),
            ({Keyword("bar/k"): 42}, "#:foo{:bar/k 42}"),
            ({Keyword("foo/k"): 42}, "#:foo{:k 42}"),
            ({Keyword("foo/k"): {Keyword("k"): 1}}, "#:foo{:k {:k 1}}"),

            (MetadataValue(ImmutableDict({Keyword("tag"): Keyword("foo")}),
                           ImmutableList([1, 2, 3])),
                "^{:tag :foo} [1 2 3]"),
            (MetadataValue(ImmutableDict({}), ImmutableList([1, 2])),
                "^{} [1 2]"),
            (ImmutableList([
                MetadataValue(ImmutableDict({Keyword("a"): 1}),
                              ImmutableDict({})),
                MetadataValue(ImmutableDict({Keyword("b"): 2}),
                              ImmutableList([])),
             ]),
                "[^{:a 1} {} ^{:b 2} []]"),
            (MetadataValue(
                ImmutableDict({Keyword("meta"): MetadataValue(
                    ImmutableDict({Keyword("inner"): True}),
                    ImmutableDict({}))}),
                Keyword("foo")),
                "^{:meta ^{:inner true} {}} :foo"),
            # `^` inside a string literal is not metadata syntax.
            ("^not-meta", '"^not-meta"'),
        ):
            self.check_parse(expected, edn_string)
            self.check_parse_all([expected], edn_string)

    def test_parser_multiple_expressions(self):
        for expected, edn_string in (
            ([], ""),
            ([], "              ,,,,          ,, ,     "),
            ([1], ",,,,,,,1,,,,,,,,,"),
            ([1, 2], "1 2"),
            ([0, Symbol("x1"), 1], "0 x1 0x1"),
            ([1, 2], "1                    2"),
            ([True, 42, False, Symbol('end')], "true 42 false end"),
            ([Symbol("a*b"), 42], 'a*b 42'),
            ([Char("a"), Char("b"), Char("c")], r"\a \b \c"),
        ):
            self.check_parse_all(expected, edn_string)
            if expected:
                self.check_parse(expected[0], edn_string)

    def check_roundtrip(self, data_input, **kw):
        self.assertEqual(data_input, loads(dumps(data_input, **kw)))

    def check_eof(self, data_input, **kw):
        with self.assertRaises(EDNDecodeError) as ctx:
            loads(data_input, **kw)

        self.assertEqual('EOF Reached', str(ctx.exception))

    def check_mismatched_delimiters(self):
        for bad_string in ("[", "(", "{", "(((((())", '"', '"\\"'):
            self.check_eof(bad_string)

    def test_dump(self):
        self.check_roundtrip({1, 2, 3})
        self.check_roundtrip({1, 2, 3}, sort_sets=True)
        self.check_roundtrip(
            {Keyword("a"): 1,
             "foo": Keyword("gone"),
             Keyword("bar"): [1, 2, 3]})
        self.check_roundtrip(uuid4())
        self.check_roundtrip(datetime.date(1354, 6, 7))
        self.check_roundtrip(datetime.datetime(1900, 6, 7, 23, 59, 59,
                                               tzinfo=pytz.utc))

    def test_proper_unicode_escape(self):
        self.check_roundtrip(u"\"")
        self.check_roundtrip(u'"')
        self.check_roundtrip(u"\\\"")
        self.check_roundtrip(u'\\"')
        self.check_roundtrip(u'\b\f\n\r\t"\\')

    def test_round_trip_conversion(self):
        edn_literals = [
            ["[ :ghi ]", "[:ghi]"],
            ["[:a #_foo 42]", "[:a 42]"],
            ["123N", "123"],
            ["-123N", "-123"],
            ["+123", "123"],
            ["+123N", "123"],
            ["123.2", "123.2"],
            ["+32.23M", "32.23M"],
            ["3.23e10", "32300000000.0"],
            ["3e10", "30000000000.0"],
        ]

        for literal in edn_literals:
            step1 = literal[0]
            step2 = loads(step1)
            step3 = dumps(step2)
            self.assertEqual(literal[1], step3)

    def test_round_trip_sets(self):
        step1 = '#{:a (1 2 3) :b}'
        step2 = loads(step1)
        step3 = dumps(step2)
        step4 = loads(step3)
        self.assertIn(Keyword("a"), step4)
        self.assertIn(Keyword("b"), step4)
        self.assertIn((1, 2, 3), step4)

    def test_round_trip_inst_short(self):
        step1 = '#inst "2011"'
        step2 = loads(step1)
        step3 = dumps(step2)
        step4 = loads(step3)
        self.assertEqual('#inst "2011-01-01"', step3)
        self.assertEqual(datetime.date(2011, 1, 1), step4)

    def test_round_trip_same(self):
        EDN_LITERALS = (
            "nil",
            "true",
            "false",
            '"hello world"',
            ":keyword",
            ":+",
            ":!",
            ":-",
            ":_",
            ":$",
            ":&",
            ":=",
            ":.",
            ":abc/def",
            "symbol",
            "123",
            "-123",
            "32.23",
            "32.23M",
            "-32.23M",
            "32M",
            "-32M",
            "-3.903495E-73M",
            "3.23e-10",
            "3e+20",
            "3E+20M",
            '["abc"]',
            '[1]',
            '[1 "abc"]',
            '[1 "abc" true]',
            '[:ghi]',
            '(:ghi)',
            '[1 "abc" true :ghi]',
            '(1 "abc" true :ghi)',
            '{"a" 2}',
            '#inst "1985-04-12T23:20:50.000000Z"',
            '#inst "2011-10-09"',
            '#uuid "f81d4fae-7dec-11d0-a765-00a0c91e6bf6"',
            '#date "19/07/1984"',
            '#{{"a" 1}}',
            '#{{"a" #{{:b 2}}}}',
            '"|"',
            "/",
            "1/3",
            '"1/3"',
            '"c"',
            r'"\n"',
            r"\c",
            r"\n",
            r"\newline",
            r"\tab",
            r"\uAA0A",
            "^{:tag :foo} [1 2 3]",
            "^{} [1 2]",
        )

        class TagDate(TaggedElement):
            def __init__(self, value):
                super(TagDate, self).__init__()
                self.name = 'date'
                self.value = datetime.datetime.strptime(
                    value,
                    "%d/%m/%Y").date()

            def __str__(self):
                return '#{} "{}"'.format(
                    self.name,
                    self.value.strftime("%d/%m/%Y"))

        add_tag('date', TagDate)

        for literal in EDN_LITERALS:
            step1 = literal
            step2 = loads(step1)
            step3 = dumps(step2)
            self.assertEqual(step1, step3)

    def check_char(self, expected, name):
        edn_data = "\\{}".format(name)
        parsed = loads(edn_data)
        self.assertIsInstance(parsed, unicode)
        self.assertEqual(expected, parsed, edn_data)

        self.assertIsInstance(parsed, Char)
        self.assertEqual(Char(expected), parsed, edn_data)

    def test_chars(self):
        # 33-126 = printable ASCII range, except space (code 32)
        for i in range(33, 127):
            ch = chr(i)
            self.check_char(ch, ch)

        for expected, name in (
                (" ", "space"),
                ("\n", "newline"),
                ("\r", "return"),
                ("\t", "tab"),
                (u"\uAA0A", "uAA0A"),
        ):
            self.check_char(expected, name)

    def test_exceptions(self):
        with self.assertRaises(EDNDecodeError):
            loads("{")

    def test_fractions(self):
        for edn_data in (
            '0/1',
            '1/1',
            '1/2',
            '1/3',
            '-5/3',
            '99999999999999999999999999999999999/999999999999999999999999991',
        ):
            self.assertEqual(edn_data, dumps(loads(edn_data)), edn_data)

    def test_symbolic_values(self):
        import math

        # Parsing the EDN symbolic values yields the matching float.
        self.assertEqual(float("inf"), loads("##Inf"))
        self.assertEqual(float("-inf"), loads("##-Inf"))
        self.assertTrue(math.isnan(loads("##NaN")))

        # Dumping non-finite floats produces the symbolic values, so that
        # round-tripping does not silently turn them into Symbols.
        self.assertEqual("##Inf", dumps(float("inf")))
        self.assertEqual("##-Inf", dumps(float("-inf")))
        self.assertEqual("##NaN", dumps(float("nan")))

        self.check_roundtrip(float("inf"))
        self.check_roundtrip(float("-inf"))
        self.assertTrue(math.isnan(loads(dumps(float("nan")))))

    def test_keyword_keys(self):
        unchanged = (
            None,
            True,
            1,
            "foo",
            {},
            {True: 42},
            {25: 42},
            {3.14: "test"},
            {Keyword("foo"): "something"},
            {Symbol("foo"): "something"},
            ["foo", "bar"],
            ("foo", "bar"),
            {1: {2: 3}},
            ImmutableDict({1: 2}),
        )

        for case in unchanged:
            self.check_roundtrip(case, keyword_keys=True)

        keyworded_keys = (
            ("{:foo 42}", {"foo": 42}),
            ("{:a {:b {:c 42} :d 1}}", {"a": {"b": {"c": 42}, "d": 1}}),
            ("[{:a 42} {:b 25}]", [{"a": 42}, {"b": 25}]),
            ("({:a 42} {:b 25})", ({"a": 42}, {"b": 25})),
            ("{1 [{:a 42}]}", {1: [{"a": 42}]}),
            ("{:foo 1}", ImmutableDict({"foo": 1})),
        )

        for expected, data in keyworded_keys:
            self.assertEqual(expected, dumps(data, keyword_keys=True))

        self.assertEqual(
                {Keyword("a"): {Keyword("b"): 2}, 3: 4},
                loads(dumps({Keyword("a"): {"b": 2}, 3: 4}, keyword_keys=True)))

    def test_sort_keys(self):
        cases = (
            ('{"a" 4 "b" 5 "c" 3}', OrderedDict([("c", 3), ("b", 5), ("a", 4)])),
            ('{1 0 2 0 "a" 0}', {"a": 0, 1: 0, 2: 0}),
            ('[{"a" 1 "b" 1}]', [OrderedDict([("b", 1), ("a", 1)])]),
        )

        for expected, data in cases:
            self.check_dumps(expected, data, sort_keys=True)

        self.check_dumps('{:a 1 :b 1 :c 1 :d 1}',
                         {"a": 1, "d": 1, "b": 1, "c": 1},
                         sort_keys=True, keyword_keys=True)

    def test_sort_sets(self):
        def misordered_set_sequence():
            """"
            Return a tuple that, if put in a set then iterated over, doesn't
            yield elements in the original order
            """
            while True:
                seq = tuple(random.sample(range(10000), random.randint(2, 8)))
                s = set(seq)
                if tuple(s) != seq:
                    return seq

        for _ in range(10):
            seq = misordered_set_sequence()
            self.check_roundtrip(set(seq))
            self.check_dumps("#{{{}}}".format(" ".join(str(i) for i in sorted(seq))),
                             set(seq),
                             sort_sets=True)

    def test_indent(self):
        fixture = {"foo": "bar"}
        self.check_dumps('{"foo" "bar"}', fixture, indent=None)

        fixture = {Keyword("a"): {Keyword("b"): "foo"}}
        self.check_dumps('''\
{
:a {
:b "foo"
}
}''', fixture, indent=0)

        fixture = (1, Keyword("b"), "foo")
        self.check_dumps('''\
(
 1
 :b
 "foo"
)''', fixture, indent=1)

        fixture = [1, Keyword("b"), "foo", {Keyword("foo"): Keyword("bar")}]
        self.check_dumps('''\
[
  1
  :b
  "foo"
  {
    :foo :bar
  }
]''', fixture, indent=2)

        fixture = {1, 2, 3}
        self.check_dumps('''\
#{
    1
    2
    3
}''', fixture, indent=4, sort_sets=True)

        fixture = [{"a": 42}]
        self.check_dumps('''\
[
  {
    :a 42
  }
]''', fixture, keyword_keys=True, indent=2)

        fixture = [[1, 2, 3]]
        self.check_dumps('''\
[
  [
    1
    2
    3
  ]
]''', fixture, indent=2)

        fixture = {
            "a": "foo",
            "b": {"c": [Keyword("a"), Keyword("b"), Keyword("c")]},
            "d": {1, 2, 3},
            "e": (
                datetime.date(2011, 10, 9),
                UUID("urn:uuid:1e4856a2-085e-45df-93e1-41a0c7aeab2e"),
                datetime.datetime(2012, 12, 22, 19, 40, 18, 0, tzinfo=pytz.utc)
            )
        }
        self.check_dumps('''\
{
  :a "foo"
  :b {
    :c [
      :a
      :b
      :c
    ]
  }
  :d #{
    1
    2
    3
  }
  :e (
    #inst "2011-10-09"
    #uuid "1e4856a2-085e-45df-93e1-41a0c7aeab2e"
    #inst "2012-12-22T19:40:18.000000Z"
  )
}''', fixture, keyword_keys=True, sort_keys=True, sort_sets=True, indent=2)

    def test_discard(self):
        for expected, edn_data in (
            ('[x]', '[x #_ z]'),
            ('[z]', '[#_ x z]'),
            ('[x z]', '[x #_ y z]'),
            ('{1 4}', '{1 #_ 2 #_ 3 4}'),
            ('[1 2]', '[1 #_ [ #_ [ #_ [ #_ [ #_ 42 ] ] ] ] 2 ]'),
            ('[1 2 11]', '[1 2 #_ #_ #_ #_ 4 5 6 #_ 7 #_ #_ 8 9 10 11]'),
            ('()', '(#_(((((((1))))))))'),
            ('[6]', '[#_ #_ #_ #_ #_ 1 2 3 4 5 6]'),
            ('[4]', '[#_ #_ 1 #_ 2 3 4]'),
            ('{:a 1}', '{:a #_:b 1}'),
            ('[42]', '[42 #_ {:a [1 2 3 4] true false 1 #inst "2017"}]'),
            ('#{1}', '#{1 #_foo}'),
            ('"#_ foo"', '"#_ foo"'),
            (r'[\# _]', r'[\# _]'),
            ('[_]', r'[#_\# _]'),
            ('[1]', '[1 #_\n\n42]'),
            ('{}', '{#_ 1}'),
        ):
            self.assertEqual(expected, dumps(loads(edn_data)), edn_data)

    def test_discard_syntax_errors(self):
        for edn_data in ('#_', '#_ #_ 1', '#inst #_ 2017', '[#_]'):
            with self.assertRaises(EDNDecodeError):
                loads(edn_data)

    def test_discard_all(self):
        for edn_data in (
            '42', '-1', 'nil', 'true', 'false', '"foo"', '\\space', '\\a',
            ':foo', ':foo/bar', '[]', '{}', '#{}', '()', '(a)', '(a b)',
            '[a [[[b] c]] 2]', '#inst "2017"',
        ):
            self.assertEqual([1], loads('[1 #_ {}]'.format(edn_data)), edn_data)
            self.assertEqual([1], loads('[#_ {} 1]'.format(edn_data)), edn_data)

            self.assertEqual(None, loads('#_ {}'.format(edn_data)))

            for coll in ('[%s]', '(%s)', '{%s}', '#{%s}'):
                expected = coll % ""
                edn_data = coll % '#_ {}'.format(edn_data)
                self.assertEqual(expected, dumps(loads(edn_data)), edn_data)

    def test_chained_discards(self):
        for expected, edn_data in (
            ('[]', '[#_ 1 #_ 2 #_ 3]'),
            ('[]', '[#_ #_ 1 2 #_ 3]'),
            ('[]', '[#_ #_ #_ 1 2 3]'),
        ):
            self.assertEqual(expected, dumps(loads(edn_data)), edn_data)

    def test_custom_tags(self):
        @tag("dog")
        def parse_dog(name):
            return {
                "kind": "dog",
                "name": name,
                "message": "woof-woof",
            }

        @tag("cat")
        class Cat(TaggedElement):
            def __init__(self, name):
                self.name = name

        dog = loads("#dog \"Max\"")
        self.assertEqual(
                {"kind": "dog", "name": "Max", "message": "woof-woof"}, dog)

        cat = loads("#cat \"Alex\"")
        self.assertIsInstance(cat, Cat)
        self.assertEqual("Alex", cat.name)

        remove_tag("cat")
        with self.assertRaises(EDNDecodeError) as ctx:
            loads("#cat \"Alex\"")
        self.assertEqual(
            "Don't know how to handle tag cat", str(ctx.exception))

        add_tag("cat", Cat)
        cat = loads("#cat \"Alex\"")
        self.assertIsInstance(cat, Cat)
        self.assertEqual("Alex", cat.name)

    def test_legacy_ply_kwargs_ignored(self):
        self.assertEqual([1, 2], loads("[1 2]", debug=True, write_ply_tables=False))
        self.assertEqual([[1], [2]], edn_parse.parse_all("[1] [2]", debug=True, write_ply_tables=False))

    def test_lexer_input_and_token_interface(self):
        lexer = edn_lex.lex()
        lexer.input(":a 1")
        self.assertEqual("LexToken(KEYWORD,Keyword(a),1,0)", repr(lexer.token()))
        self.assertEqual("LexToken(INTEGER,1,1,3)", repr(lexer.token()))
        self.assertIsNone(lexer.token())

    def test_parser_edge_cases(self):
        import decimal

        self.check_parse(-26, "-0x1a")
        self.check_parse(255, "+0xFF")
        self.check_parse(decimal.Decimal("1e-5"), "1e-5M")
        self.check_parse(decimal.Decimal("1.5e+2"), "1.5e+2M")
        self.check_parse(decimal.Decimal("0"), "0M")
        self.check_parse([1, 2], "[1 ; comment\n 2] ; eof comment")
        self.check_parse([1, 2, 3], "[1\r\n 2 ; comment\r\n 3]\r\n")
        self.check_parse([Keyword("a"), 1], b"[:a 1]")
        self.check_parse(datetime.date(2020, 1, 1), '#inst #_ "bad" "2020-01-01"')
        self.check_parse(
            MetadataValue(ImmutableDict({Keyword("a"): 1}), Keyword("keep")),
            "^{:a 1} #_ :skip :keep",
        )

    def test_malformed_inputs(self):
        for bad_input in (
            "[1 2)", "{1 2]", "(1 2}",
            "]", "}", ")",
            "[", "{", "(", "#{",
            "{:a}", '"abc', r'"abc\"',
            "`", "#1", "#:ns 1",
        ):
            with self.assertRaises(EDNDecodeError, msg=bad_input):
                loads(bad_input)

    def test_deep_nesting(self):
        n = 500
        nested_vec = loads("[" * n + "]" * n)
        cur = nested_vec
        for _ in range(n - 1):
            self.assertEqual(1, len(cur))
            cur = cur[0]
        self.assertEqual(ImmutableList([]), cur)

        nested_list = loads("(" * n + ")" * n)
        cur = nested_list
        for _ in range(n - 1):
            self.assertEqual(1, len(cur))
            cur = cur[0]
        self.assertEqual((), cur)

        self.assertEqual([1], loads("[" + "#_ " * n + "0 " * n + "1]"))


class EdnInstanceTest(unittest.TestCase):
    def test_hashing(self):
        pop_count = len(set(map(hash,
                                ["db/id",
                                 Keyword("db/id"),
                                 Symbol("db/id")])))
        self.assertEqual(pop_count, 3)

    def test_equality(self):
        self.assertTrue("db/id" != Keyword("db/id"))
        self.assertTrue("db/id" != Symbol("db/id"))
        self.assertTrue(Symbol("db/id") != Keyword("db/id"))
        self.assertTrue("db/id" == "db/id")
        self.assertTrue(Keyword("db/id") == Keyword("db/id"))
        self.assertTrue(Symbol("db/id") == Symbol("db/id"))


class ImmutableDictTest(unittest.TestCase):
    def test_mutation(self):
        x = ImmutableDict({})

        def mutate():
            # noinspection PyUnresolvedReferences
            x["foo"] = "bar"

        self.assertRaises(TypeError, mutate)


class ImmutableListTest(unittest.TestCase):
    def test_list(self):
        x = ImmutableList([1, 2, 3])
        self.assertTrue(x == [1, 2, 3])

        self.assertTrue(x.index(1) == 0)
        self.assertTrue(x.count(3) == 1)
        self.assertTrue(x.insert(0, 0) == [0, 1, 2, 3])

        y = ImmutableList([3, 1, 4])
        self.assertTrue(y.sort() == [1, 3, 4])


class CharTest(unittest.TestCase):
    def test_new_ok(self):
        for c in " abc123\x12$*\n\r!\"{":
            self.assertEqual(c, Char(c), c)

    def test_new_fail(self):
        self.assertRaises(AssertionError, lambda: Char("some string"))


class MetadataTest(unittest.TestCase):
    def test_dumps_simple_keyword_metadata(self):
        obj = MetadataValue({Keyword("tag"): Keyword("foo")}, [1, 2, 3])
        self.assertEqual(dumps(obj), "^{:tag :foo} [1 2 3]")

    def test_dumps_empty_metadata_map(self):
        obj = MetadataValue({}, [1, 2])
        self.assertEqual(dumps(obj), "^{} [1 2]")

    def test_dumps_metadata_on_map_value(self):
        obj = MetadataValue({Keyword("source"): "test"},
                            {Keyword("type"): Keyword("node")})
        self.assertEqual(dumps(obj), '^{:source "test"} {:type :node}')

    def test_dumps_metadata_nested_in_list(self):
        inner = MetadataValue({Keyword("tag"): Keyword("x")},
                              {Keyword("a"): 1})
        obj = [inner, {Keyword("b"): 2}]
        self.assertEqual(dumps(obj), "[^{:tag :x} {:a 1} {:b 2}]")

    def test_dumps_metadata_on_keyword(self):
        obj = MetadataValue({Keyword("doc"): "a keyword"}, Keyword("my-kw"))
        self.assertEqual(dumps(obj), '^{:doc "a keyword"} :my-kw')

    def test_dumps_metadata_with_indent(self):
        # With indent set, the metadata map itself is multi-line formatted just
        # like any other map: indentation is applied at every level uniformly.
        obj = MetadataValue({Keyword("tag"): Keyword("foo")}, [1, 2])
        self.assertEqual(dumps(obj, indent=2),
                         "^{\n  :tag :foo\n} [\n  1\n  2\n]")

    def test_metadata_value_equality(self):
        a = MetadataValue({Keyword("x"): 1}, [1, 2])
        b = MetadataValue({Keyword("x"): 1}, [1, 2])
        self.assertEqual(a, b)
        # metadata is transparent: two MetadataValues with the same wrapped value
        # compare equal regardless of differing metadata annotations
        c = MetadataValue({Keyword("x"): 2}, [1, 2])
        self.assertEqual(a, c)
        # transparent comparison with the raw value
        self.assertEqual(a, [1, 2])
        self.assertNotEqual(a, [1, 2, 3])


class ToPythonTest(unittest.TestCase):
    def test_nested_maps_vectors_lists_and_keywords(self):
        result = to_python(loads("{:a [1 {:b :c}] :d (:e 2)}"))
        self.assertEqual(result, {'a': [1, {'b': 'c'}], 'd': ('e', 2)})
        self.assertIs(type(result), dict)
        self.assertIs(type(result['a']), list)
        self.assertIs(type(result['a'][1]), dict)
        self.assertIs(type(result['d']), tuple)

    def test_preserve_keyword_namespaces(self):
        result = to_python(loads("#:ns {:a :other/b}"))
        self.assertEqual(result, {'ns/a': 'other/b'})
        self.assertIs(type(result), dict)

    def test_sets_converted_with_hashable_elements(self):
        simple = to_python(loads("#{:a :b}"))
        self.assertEqual(simple, {'a', 'b'})
        self.assertIs(type(simple), set)

        compound = to_python(loads("#{[1 2]}"))
        self.assertEqual(compound, {ImmutableList([1, 2])})
        self.assertIs(type(compound), set)

    def test_compound_map_keys_stay_hashable(self):
        result = to_python(loads("{{:x 1} :y (:k 1) :z}"))
        self.assertIs(type(result), dict)
        self.assertEqual(result[ImmutableDict({Keyword('x'): 1})], 'y')
        self.assertEqual(result[('k', 1)], 'z')

    def test_unwrap_metadata_value(self):
        result = to_python(loads('^{:doc "hi"} {:a :b}'))
        self.assertEqual(result, {'a': 'b'})
        self.assertIs(type(result), dict)

    def test_plain_python_containers_and_scalars(self):
        obj = {
            Keyword('list'): [Keyword('k'), Symbol('foo'), Char('x'), None, 42],
            'set': {Keyword('s')},
        }
        result = to_python(obj)
        self.assertEqual(result, {
            'list': ['k', Symbol('foo'), Char('x'), None, 42],
            'set': {'s'},
        })
        self.assertIs(type(result), dict)
        self.assertIs(type(result['list']), list)
        self.assertIs(type(result['set']), set)
        self.assertIsInstance(result['list'][1], Symbol)
        self.assertIsInstance(result['list'][2], Char)

    def test_lossy_key_collision_last_wins(self):
        result = to_python(loads('{:a 1 "a" 2}'))
        self.assertEqual(result, {'a': 2})
        self.assertIs(type(result), dict)


class DumpDefaultTest(unittest.TestCase):
    def test_top_level_custom_object(self):
        class Point(object):
            def __init__(self, x, y):
                self.x = x
                self.y = y

            def __str__(self):
                return "Point({}, {})".format(self.x, self.y)

        p = Point(1, 2)
        result = dumps(p, default=lambda o: [o.x, o.y])
        self.assertEqual(result, "[1 2]")
        self.assertEqual(
            edn_dump.udump(p, default=lambda o: [o.x, o.y]),
            "[1 2]",
        )

    def test_falsy_and_primitive_values_returned_by_default(self):
        class Box(object):
            def __init__(self, value):
                self.value = value

        cases = (
            ("nil", None, "nil"),
            ("false", False, "false"),
            ("zero", 0, "0"),
            ("empty string", "", '""'),
            ("empty vector", [], "[]"),
            ("empty map", {}, "{}"),
        )
        for label, value, expected in cases:
            with self.subTest(label=label):
                self.assertEqual(
                    dumps(Box(value), default=lambda o: o.value),
                    expected,
                )

    def test_nested_custom_objects_in_containers_and_metadata(self):
        class Token(object):
            def __init__(self, value):
                self.value = value

            def __hash__(self):
                return hash(self.value)

            def __eq__(self, other):
                return isinstance(other, Token) and self.value == other.value

        def encode(o):
            if isinstance(o, Token):
                return o.value
            raise TypeError(o)

        self.assertEqual(dumps([Token(1), Token(2)], default=encode), "[1 2]")
        self.assertEqual(
            dumps(ImmutableList([Token(1)]), default=encode), "[1]"
        )
        self.assertEqual(dumps((Token(1), Token(2)), default=encode), "(1 2)")
        self.assertEqual(dumps({Token(1)}, default=encode), "#{1}")
        self.assertEqual(dumps(frozenset([Token(1)]), default=encode), "#{1}")
        self.assertEqual(
            dumps({Token(Keyword("k")): Token("v")}, default=encode),
            '{:k "v"}',
        )
        self.assertEqual(
            dumps(ImmutableDict({Token(Keyword("k")): Token(1)}), default=encode),
            "{:k 1}",
        )
        meta_obj = MetadataValue(
            Token({Keyword("tag"): Token("custom")}),
            Token([Token(1)]),
        )
        self.assertEqual(
            dumps(meta_obj, default=encode),
            '^{:tag "custom"} [1]',
        )

    def test_preserves_formatting_options(self):
        class Record(object):
            def __init__(self, data):
                self.data = data

        raw = [{"b": 2, "a": 1}]
        wrapped = [Record({"b": 2, "a": 1})]
        opts = dict(indent=2, keyword_keys=True, sort_keys=True)
        self.assertEqual(
            dumps(wrapped, default=lambda o: o.data, **opts),
            dumps(raw, **opts),
        )
        self.assertEqual(
            dumps(Record({3, 1, 2}), default=lambda o: o.data, sort_sets=True),
            "#{1 2 3}",
        )
        self.assertEqual(
            dumps(
                Record(b"caf\xe9"),
                default=lambda o: o.data,
                string_encoding="latin-1",
            ),
            u'"caf\xe9"',
        )

    def test_chained_conversions_and_tagged_element(self):
        class Outer(object):
            def __init__(self, inner):
                self.inner = inner

        class Inner(object):
            def __init__(self, value):
                self.value = value

        class TaggedPoint(TaggedElement):
            def __init__(self, coords):
                self.coords = coords

            def __str__(self):
                return "#pt [{} {}]".format(self.coords[0], self.coords[1])

        def encode(o):
            if isinstance(o, Outer):
                return o.inner
            if isinstance(o, Inner):
                return o.value
            raise TypeError(o)

        self.assertEqual(dumps(Outer(Inner([1, 2])), default=encode), "[1 2]")
        self.assertEqual(
            dumps(Inner((3, 4)), default=lambda o: TaggedPoint(o.value)),
            "#pt [3 4]",
        )

    def test_repeated_shared_object_not_treated_as_cycle(self):
        class Point(object):
            def __init__(self, x, y):
                self.x = x
                self.y = y

        class Pair(object):
            def __init__(self, item):
                self.item = item

        p = Point(1, 2)

        def encode(o):
            if isinstance(o, Point):
                return [o.x, o.y]
            if isinstance(o, Pair):
                return [o.item, o.item]
            raise TypeError(o)

        self.assertEqual(dumps([p, p], default=encode), "[[1 2] [1 2]]")
        self.assertEqual(dumps(Pair(p), default=encode), "[[1 2] [1 2]]")

    def test_builtin_types_and_tagged_element_bypass_default(self):
        class CustomTag(TaggedElement):
            def __str__(self):
                return '#custom "ok"'

        def fail_if_called(o):
            raise AssertionError("default should not be called for {!r}".format(o))

        payload = {
            Keyword("nil"): None,
            Keyword("bool"): True,
            Keyword("num"): [1, 1.5, fractions.Fraction(1, 2)],
            Keyword("str"): "hello",
            Keyword("sym"): Symbol("foo"),
            Keyword("char"): Char("a"),
            Keyword("tuple"): (1, 2),
            Keyword("set"): {3},
            Keyword("meta"): MetadataValue({Keyword("m"): 1}, [2]),
            Keyword("tag"): CustomTag(),
        }
        result = dumps(payload, default=fail_if_called)
        self.assertIn('#custom "ok"', result)

    def test_raises_not_implemented_without_default(self):
        class Unsupported(object):
            pass

        with self.assertRaises(NotImplementedError):
            dumps(Unsupported())
        with self.assertRaises(NotImplementedError):
            dumps(Unsupported(), default=None)

    def test_propagates_exception_from_default(self):
        class Unsupported(object):
            pass

        def reject(o):
            raise TypeError("cannot serialize {!r}".format(type(o).__name__))

        with self.assertRaises(TypeError) as ctx:
            dumps(Unsupported(), default=reject)
        self.assertIn("Unsupported", str(ctx.exception))

    def test_detects_circular_references(self):
        class Node(object):
            def __init__(self, target=None):
                self.target = target

        self_node = Node()
        node_a = Node()
        node_b = Node(node_a)
        node_a.target = node_b
        list_node = Node()

        cases = (
            ("self-return", self_node, lambda o: o),
            ("mutual two-object loop", node_a, lambda o: o.target),
            ("nested container loop", list_node, lambda o: [o]),
        )
        for cycle_kind, obj, encoder in cases:
            with self.subTest(cycle_kind=cycle_kind):
                with self.assertRaises(ValueError) as ctx:
                    dumps(obj, default=encoder)
                self.assertIn("Circular reference", str(ctx.exception))


class StrictDuplicateTest(unittest.TestCase):
    def test_default_mode_preserves_duplicates(self):
        cases = (
            ('duplicate map key', '{:a 1 :a 2}', ImmutableDict({Keyword('a'): 2})),
            ('namespaced map clash', '#:a{:x 1 :a/x 2}', ImmutableDict({Keyword('a/x'): 2})),
            ('duplicate set element', '#{1 2 1}', frozenset([1, 2])),
        )
        for label, text, expected in cases:
            with self.subTest(case=label, text=text):
                self.assertEqual(expected, loads(text))

    def test_strict_mode_rejects_duplicates(self):
        cases = (
            ('duplicate map key', '{:a 1 :a 2}', 'Duplicate key'),
            ('nested duplicate key', '[{:a 1 :a 2}]', 'Duplicate key'),
            ('namespaced map clash', '#:a{:x 1 :a/x 2}', 'Duplicate key'),
            ('duplicate set element', '#{1 2 1}', 'Duplicate set element'),
        )
        for label, text, expected_msg in cases:
            with self.subTest(case=label, text=text):
                with self.assertRaises(EDNDecodeError) as ctx:
                    loads(text, strict=True)
                self.assertIn(expected_msg, str(ctx.exception))

    def test_strict_mode_accepts_unique_and_discarded_duplicates(self):
        self.assertEqual(
            ImmutableDict({Keyword('a'): 1, Keyword('b'): 2}),
            loads('{:a 1 :b 2}', strict=True),
        )
        self.assertEqual(frozenset([1, 2, 3]), loads('#{1 2 3}', strict=True))
        self.assertEqual(
            ImmutableDict({Keyword('a'): 1}),
            loads('{:a 1 #_ :a #_ 2}', strict=True),
        )

    def test_loads_all_forwards_strict(self):
        with self.assertRaises(EDNDecodeError):
            edn_parse.parse_all('1 {:a 1 :a 2}', strict=True)


class TokenBoundaryTest(unittest.TestCase):
    def test_rejects_malformed_tokens(self):
        cases = (
            ('digits then letters', '123abc'),
            ('ordinal', '1st place'),
            ('date-like bare token', '2026-12-09'),
            ('float then letters', '3.14junk'),
            ('float with two dots', '3.14.15'),
            ('float with double M', '1.0MM'),
            ('leading-zero octal-like', '007'),
            ('leading-zero int', '01'),
            ('signed leading-zero int', '-01'),
            ('negative int then letters', '-123abc'),
            ('positive int then letters', '+123abc'),
            ('negative float then letters', '-3.14junk'),
            ('leading dot float', '.5'),
            ('bigint then digits', '123N456'),
            ('invalid hex digit', '0x1G'),
            ('uppercase 0X prefix', '0X1'),
            ('ratio then letters', '1/2abc'),
            ('double slash ratio', '1/2/3'),
            ('short unicode char', r'\u123'),
            ('5-digit unicode char', r'\u12345'),
            ('non-hex unicode char', r'\uZZZZ'),
            ('named char with suffix', r'\newlinefoo'),
            ('multi-char literal', r'\foo'),
            ('two-char literal', r'\ab'),
            ('char followed by symbol char', r'[\#_]'),
            ('char followed by set dispatch', r'[\a#{}]'),
            ('char followed by tag dispatch', r'[\a#inst "2020-01-01"]'),
            ('symbolic value with suffix', '##Infinit'),
            ('symbolic value followed by dispatch', '[##Inf#{}]'),
            ('multi-slash symbol', 'foo/bar/baz'),
            ('multi-slash symbol with dispatch', '[foo/bar#my/tag 1]'),
            ('trailing-slash symbol', 'foo/'),
            ('leading-slash symbol', '/foo'),
            ('multi-slash keyword', ':a/b/c'),
            ('multi-slash keyword with dispatch', '[:a/b#my/tag 1]'),
            ('multi-slash tag', '#a/b/c 1'),
            ('multi-slash tag with dispatch', '[#a/b#c/d 1]'),
        )
        for label, bad_input in cases:
            with self.subTest(case=label, input=bad_input):
                with self.assertRaises(EDNDecodeError):
                    loads(bad_input)

    def test_valid_tokens_adjacent_to_delimiters(self):
        self.assertEqual([123], loads('[123]'))
        self.assertEqual((3.14,), loads('(3.14)'))
        self.assertEqual({Keyword('a'): 1}, loads('{:a 1}'))
        self.assertEqual([1, 2], loads('[1,2]'))
        self.assertEqual(1, loads('1;comment'))
        self.assertEqual([1, 'a'], loads('[1"a"]'))
        self.assertEqual([Char('a'), Char('b')], loads(r'[\a\b]'))
        self.assertEqual(
            [1, MetadataValue(ImmutableDict({Keyword('a'): 1}), ImmutableList([]))],
            loads('[1^{:a 1}[]]'),
        )
        self.assertEqual(datetime.date(2020, 1, 1), loads('#inst"2020-01-01"'))
        self.assertEqual([float('inf')], loads('[##Inf]'))
        self.assertEqual([1], loads('[1#_2]'))
        self.assertEqual([1, frozenset()], loads('[1#{}]'))
        self.assertEqual([1, float('inf')], loads('[1##Inf]'))
        self.assertEqual(Symbol('foo#'), loads('foo#'))
        self.assertEqual(Symbol('foo#_2'), loads('foo#_2'))
        self.assertEqual([Symbol('foo#'), {}], loads('[foo#{}]'))
        self.assertEqual(
            [Symbol('-'), Symbol('+'), Symbol('.'), Symbol('-foo'), Symbol('+bar'), Symbol('.baz')],
            loads('[- + . -foo +bar .baz]'),
        )


class StringEscapeTest(unittest.TestCase):
    def test_supported_single_char_escapes(self):
        expected = '\t\r\n\\"\b\f'
        parsed = loads(r'"\t\r\n\\\"\b\f"')
        self.assertEqual(expected, parsed)
        self.assertEqual(expected, loads(dumps(parsed)))

    def test_bmp_unicode_escapes_and_escaped_backslash(self):
        self.assertEqual(u'A\u03bb\\u0041', loads(r'"\u0041\u03bB\\u0041"'))

    def test_valid_surrogate_pairs(self):
        expected = u'\U0001f600'
        for raw in (r'"\uD83D\uDE00"', r'"\ud83d\ude00"'):
            with self.subTest(raw=raw):
                parsed = loads(raw)
                self.assertEqual(expected, parsed)
                dumped = dumps(parsed)
                dumped.encode('utf-8')
                self.assertEqual(expected, loads(dumped))

    def test_rejects_non_edn_and_malformed_escapes(self):
        cases = (
            ('hex escape', r'"\x41"'),
            ('octal escape', r'"\101"'),
            ('null octal escape', r'"\0"'),
            ('named unicode escape', r'"\N{LATIN SMALL LETTER A}"'),
            ('8-digit unicode', r'"\U00000041"'),
            ('bell escape', r'"\a"'),
            ('vertical tab escape', r'"\v"'),
            ('single-quote escape', r'"\'"'),
            ('unknown escape', r'"\q"'),
            ('truncated unicode', r'"\u12"'),
            ('non-hex unicode', r'"\uZZZZ"'),
        )
        for label, raw in cases:
            with self.subTest(case=label, raw=raw):
                with self.assertRaises(EDNDecodeError):
                    loads(raw)

    def test_rejects_lone_and_misordered_surrogates(self):
        cases = (
            ('lone high surrogate', r'"\ud800"'),
            ('lone low surrogate', r'"\udfff"'),
            ('high surrogate + BMP char', r'"\uD83D\u0041"'),
            ('reversed surrogate pair', r'"\uDE00\uD83D"'),
            ('escaped backslash + low surrogate', r'"\\uD83D\uDE00"'),
            ('raw lone high surrogate', u'"\ud800"'),
            ('raw lone low surrogate', u'"\udfff"'),
            ('raw surrogate pair', u'"\ud83d\ude00"'),
        )
        for label, raw in cases:
            with self.subTest(case=label, raw=raw):
                with self.assertRaises(EDNDecodeError):
                    loads(raw)

    def test_dumps_rejects_lone_surrogates(self):
        cases = (
            ('lone high surrogate', u'\ud800'),
            ('lone low surrogate', u'\udfff'),
            ('embedded lone surrogates', u'a\ud800b\udfffc'),
        )
        for label, raw in cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    dumps(raw)


class EdnTypeSortHashTest(unittest.TestCase):
    def test_sort_sets_symbols_and_keywords(self):
        self.assertEqual(
            dumps(frozenset({Symbol('b'), Symbol('a')}), sort_sets=True),
            '#{a b}',
        )
        self.assertEqual(
            dumps(frozenset({Keyword('b'), Keyword('a')}), sort_sets=True),
            '#{:a :b}',
        )
        mixed = frozenset({Symbol('z'), Keyword('a')})
        dumped = dumps(mixed, sort_sets=True)
        self.assertEqual(dumped, '#{:a z}')
        self.assertEqual(loads(dumped), mixed)

    def test_total_ordering_operators(self):
        self.assertTrue(Symbol('a') < Symbol('b'))
        self.assertTrue(Symbol('a') <= Symbol('b'))
        self.assertTrue(Symbol('a') <= Symbol('a'))
        self.assertTrue(Symbol('b') >= Symbol('b'))
        self.assertTrue(Symbol('b') > Symbol('a'))
        with self.assertRaises(TypeError):
            _ = Symbol('a') <= 1

    def test_hash_cross_process_fixed_seed(self):
        code = (
            "import edn_format as e; "
            "print(hash(e.Symbol('a')), hash(e.Keyword('a')))"
        )
        outputs = []
        for _ in range(3):
            env = dict(os.environ, PYTHONHASHSEED='0')
            outputs.append(subprocess.check_output([sys.executable, '-c', code], env=env))
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[1], outputs[2])

    def test_cross_process_determinism_with_sorted_sets(self):
        code = (
            "import edn_format as e; "
            "obj = {e.Symbol('c/b'): frozenset("
            "{e.Symbol('ax/z'), e.Symbol('ax/a'), e.Keyword('x')}), "
            "e.Symbol('ax/a'): frozenset({e.Keyword('k2'), e.Keyword('k1')})}; "
            "print(e.dumps(obj, sort_keys=True, sort_sets=True))"
        )
        outputs = []
        for seed in ('1', '42', 'random'):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            outputs.append(subprocess.check_output([sys.executable, '-c', code], env=env))
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[1], outputs[2])


if __name__ == "__main__":
    unittest.main()
