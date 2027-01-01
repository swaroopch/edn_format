# `edn_format` Changelog

## v0.11.1 (2027/01/01)

* Accept carriage returns as whitespace so `loads()` and `loads_all()` can
  parse EDN with Windows line endings (#115, by @FilipNowakowicz)

## v0.11.0 (2027/01/01)

* **Breaking:** Raise `EDNDecodeError` (a `ValueError` subclass) instead of
  `NotImplementedError` when `loads()` / `loads_all()` encounters an unknown
  EDN tag, and remove the stale `ImmutableDict(...)` literal from the error
  message (#114, by @anonymouzz)

## v0.10.1 (2027/01/01)

* Make `Symbol` and `Keyword` (`BaseEdnType`) sortable via `@functools.total_ordering`
  so `dumps(..., sort_sets=True)` works on sets of symbols and keywords, and hash
  by `(self._type.__name__, self._name)` instead of class object identity for
  deterministic cross-process hashing (#113, by @anonymouzz)

## v0.10.0 (2026/12/29)

* Add optional `strict=False` parameter to `parse_all()`, `parse()`, `loads()`,
  and `loads_all()` to reject duplicate map keys (including after map namespace
  tags) and duplicate set elements with `EDNDecodeError` (#112, addresses #110)
* Enforce EDN token boundaries in the lexer so malformed numeric, character,
  symbol, keyword, tag, and symbolic-value tokens raise `EDNDecodeError` instead
  of silently truncating (#109, fixes #107)
* Replace Python's `unicode-escape` decoder with an EDN-only string escape
  decoder and reject lone surrogates (escaped and raw) in `loads()` and
  `dumps()` (#108, fixes #106)
* Remove unused top-level build and Docker files

## v0.9.0 (2026/12/06)

* Replace `ply` with a dependency-free Python stdlib lexer and explicit-stack
  iterative parser, removing `ply` from `requirements.txt` and supporting deeply
  nested structures without hitting `RecursionError` (#100, closes #99)
* Add `to_python()` helper to convert parsed EDN objects to plain Python types (#101)
* Add optional `default` callback to `dumps()` and `udump()` for serializing
  custom Python objects (#102)
* Test on Python 3.14, 3.15, and 3.16-dev (#98, #103)

## v0.8.0 (2026/06/17)

* Add support for EDN metadata (`^{...} value`). A new `MetadataValue` class
  wraps a value with its metadata; the lexer recognizes `^` as a metadata
  prefix and the parser produces `MetadataValue` instances. `dumps` serializes
  `MetadataValue` back to the canonical `^M V` form. (by @dgshep)
* Fix t_HEX_INTEGER to accept lower-case digits a-f (by @mdbenito)
* Support EDN symbolic values so non-finite floats round-trip (by @gaoflow)
* Disallow `[]=` on `ImmutableDict`
* Support Python 3.10+

## v0.7.5 (2020/11/06)

* No changes to library code
* Migrated from Travis to GitHub Actions, to enable running tests on creating pull request + easy publishing to PyPI.

## v0.7.4 (2020/10/21)

* `Char` subclasses `unicode` instead of `str` in Python 2 in order to support unicode characters

## v0.7.3 (2020/10/20)

* Add a `Char` class to deal with EDN characters.
  It subclasses `str` so it’s backward compatible.

## v0.7.2 (2020/05/04)

* Fix an issue on how we read the requirements when installing the package

## v0.7.1 (2020/04/04)

* Add support for map namespace syntax
* Add `Keyword.namespace` and `Keyword#with_namespace`

## v0.7.0 (2019/12/20)

* Add pretty-printing with `indent` parameter added to `dumps`
* Update float regex to handle `M` suffix
* Contributor setup : Migrate from Vagrant to Docker
* Update Development Status to "5 - Production/Stable"
* Run Travis tests on Python 3.8

## v0.6.5 (2019/11/03)

* Parse integers in hexadecimal notation
* Disallow `0`-prefixed integers other than zero itself

## v0.6.4 (2019/09/14)

* Add an `edn_parse.tag` decorator

## v0.6.3 (2019/04/16)

* Add support for Unicode char literals

## v0.6.2 (2019/01/04)

* Parse `nil` and booleans as symbols

## v0.6.1 (2018/09/21)

* Use mutable data structures to improve parsing time
* Run Travis tests on Python 3.7

## v0.6.0 (2018/09/08)

* Fix vector parser to use `ImmutableList`
* Fix parsing of exact-precision floats with a negative exposant
* Support all ASCII characters
* Add a `sort_sets` optional argument to `dumps`
* Raise custom exceptions on syntax errors
* Support fractions
* Support `#_`

## v0.5.13 (2017/10/08)

* Convert requirements from exact to minimum

## v0.5.12 (2017/02/14)

* Unbreak tests on Python 2.x
* PEP8 style fixes

## v0.5.11 (2017/02/14)

* Add a `sort_keys` optional keyword argument to `dumps`
* Correctly parse floats with an exponent

## v0.5.10 (2017/02/13)

* Support string-\>keyword keys in `dumps`
* Add Travis config
* Bump dependencies

## v0.5.9 (2015/07/09)

* Add support to dump `#inst` with microseconds

## v0.5.8 (2015/06/19)

* Fix Python 2/3 support

## v0.5.7 (2015/06/08)

* Fix Python 3 `unichr`/`chr` incompatibility
* Changed Python version detection from exactly equal to 3 to greater than or
  equal to 3

## v0.5.6 (2015/05/31)

* Make UTF-8 the default expectation of text type

## v0.5.5 (2015/05/25)

* Fixed string parsing and escaping
* Unicode now consistently used internally
* New method `dumpu` added that returns unicode
* `dumps` method now takes optional encoding arguments: `output_encoding`
  (specifies encoding of output string) and `string_encoding` (specifies
  encoding of non-unicode strings in object to be serialized), both default to
  `'utf-8'`
* `loads` now takes optional argument `input_encoding`, defaults to `'utf-8'`
* New method `loadu` added that assumes unicode input
* Bump dependencies

## v0.5.4 (2015/02/26)

* Fix parsing of booleans before comma

## v0.5.3 (2014/05/03)

## v0.5 (2014/01/25)

* Fix `BaseEdnType.__hash__`
* Fix equality
* Handle escape sequences in strings
* Allow backslashed double-quotes in strings
* Add `<`, `>`, `@`

## v0.4 (2014/01/24)

* Parse empty collections
* Raise an exception on syntax error
* Improves patterns for `SYMBOL`, `TAG`, and `KEYWORD` to more closely match
  the [EDN specifications][spec]
* Improve Python 3 support

[spec]: https://github.com/edn-format/edn

## v0.3.6 (2014/01/15)

First published release.
