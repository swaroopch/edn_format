# edn_format #

Implements the [EDN format](https://github.com/edn-format/edn) in Python.

All features of EDN are implemented, including custom tagged elements.

![Build Status](https://github.com/swaroopch/edn_format/workflows/build/badge.svg)
[![PyPI version](https://img.shields.io/pypi/v/edn_format.svg)](https://pypi.org/project/edn_format/)

## Installation ##

    pip install edn_format

## Usage ##

```pycon
>>> import edn_format
>>> edn_format.dumps({1, 2, 3})
'#{1 2 3}'
>>> edn_format.loads("[1 true nil]")
[1, True, None]
>>> edn_format.loads_all("1 2 3 4")
[1, 2, 3, 4]
```


In general, `edn_format.loads(edn_format.dumps(obj)) == obj`. If this is
false, it may be a bug.

See `tests.py` for full details.

## Contributors ##

Special thanks to the following contributors for making this library
usable:

- [@bfontaine](https://github.com/bfontaine)
- [@marianoguerra](https://github.com/marianoguerra)
- [@bitemyapp](https://github.com/bitemyapp)
- [@jashugan](https://github.com/jashugan)
- [@exilef](https://github.com/exilef)

## FAQ ##

### Why immutable list & dict? ###

IIRC, it was related to https://github.com/edn-format/edn#rationale :

> edn will yield distinct object identities when read, unless a reader implementation goes out of its way to make such a promise. Thus **the resulting values should be considered immutable**, and a reader implementation should yield values that ensure this, to the extent possible.

### How do I load EDN as plain Python dicts with string keys? ###

`edn_format.loads()` returns immutable collections and `Keyword` objects so valid EDN (like maps used as keys, or `{:a 1 "a" 2}`) round-trips cleanly. If you want plain Python `dict`, `list`, and `set` objects with string keys and keyword values instead, wrap the result with `edn_format.to_python()`:

```pycon
>>> import edn_format
>>> edn_format.to_python(edn_format.loads("{:a [1 {:b :c}]}"))
{'a': [1, {'b': 'c'}]}
```

`to_python()` converts `ImmutableDict` to `dict`, `ImmutableList` to `list`, `frozenset` to `set`, `Keyword` to `str` (`:ns/name` becomes `"ns/name"`), and unwraps `MetadataValue`, while keeping compound map keys and set elements hashable. Note that converting keywords to strings is lossy when a map contains both `:a` and `"a"` (the last key wins).
