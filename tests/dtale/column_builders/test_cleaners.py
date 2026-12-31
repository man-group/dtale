# coding=utf-8
import sys

import mock
import numpy as np
import pandas as pd
import pytest
import six

from dtale.column_builders import ColumnBuilder, clean_code, get_cleaner_configs
from tests.dtale import build_data_inst
from tests.dtale.column_builders.test_column_builders import verify_builder

ZERO_WIDTH_SPACE = six.unichr(0x200B)
VISIBLE_CHARS = ["€5 £3", "it’s 20°C", "café 東京", "a\tb\nc\r\nd", "«؛،ـ»"]


@pytest.mark.unit
def test_drop_multispace():
    df = pd.DataFrame(dict(foo=["a  b"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["drop_multispace"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "a b")


@pytest.mark.unit
def test_drop_punctuation():
    df = pd.DataFrame(dict(foo=["a'b"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["drop_punctuation"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "ab")


@pytest.mark.unit
def test_drop_stopwords():
    df = pd.DataFrame(dict(foo=["foo bar biz"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["stopwords"], "stopwords": ["bar"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "foo biz")


@pytest.mark.unit
def test_nltk_stopwords():
    pytest.importorskip("nltk")
    df = pd.DataFrame(dict(foo=["foo do biz"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["nltk_stopwords"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "foo biz")


@pytest.mark.unit
def test_drop_numbers():
    df = pd.DataFrame(dict(foo=["a999b"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["drop_numbers"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "ab")


@pytest.mark.unit
def test_keep_alpha(unittest):
    df = pd.DataFrame(dict(foo=["a999b"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["keep_alpha"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "ab")


@pytest.mark.unit
def test_normalize_accents(unittest):
    df = pd.DataFrame(dict(foo=["naive cafe"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["normalize_accents"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)

    def test(col):
        unittest.assertEqual(col.values[0], "naive cafe")
        return True

    verify_builder(builder, test)


@pytest.mark.unit
def test_drop_all_space():
    df = pd.DataFrame(dict(foo=["a b"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["drop_all_space"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "ab")


@pytest.mark.unit
def test_drop_repeated_words(unittest):
    df = pd.DataFrame(dict(foo=["foo foo bar"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["drop_repeated_words"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "foo bar")


@pytest.mark.unit
def test_add_word_number_space():
    df = pd.DataFrame(dict(foo=["a999b"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["add_word_number_space"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "a 999 b")


@pytest.mark.unit
def test_drop_repeated_chars():
    df = pd.DataFrame(dict(foo=["aab"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})
    cfg = {"col": "foo", "cleaners": ["drop_repeated_chars"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "ab")


@pytest.mark.unit
def test_update_case(unittest):
    df = pd.DataFrame(dict(foo=["a b"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})

    cfg = {"col": "foo", "cleaners": ["update_case"], "caseType": "upper"}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "A B")


@pytest.mark.unit
def test_space_vals_to_empty():
    df = pd.DataFrame(dict(foo=["  ", "", "a"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})

    cfg = {"col": "foo", "cleaners": ["space_vals_to_empty"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: sum(col == "") == 2)


@pytest.mark.unit
def test_hidden_chars():
    df = pd.DataFrame(dict(foo=["  ", "", "a"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})

    cfg = {"col": "foo", "cleaners": ["hidden_chars"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: sum(col.isnull()) == 0)


@pytest.mark.unit
def test_replace_hyphens_w_space():
    df = pd.DataFrame(dict(foo=["a‐b᠆c﹣d－e⁃f−g", "", "a"]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})

    cfg = {"col": "foo", "cleaners": ["replace_hyphen_w_space"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.values[0] == "a b c d e f g")


@pytest.mark.unit
def test_multiple_cleaners(unittest):
    df = pd.DataFrame(dict(foo=["a999b", " "]))
    data_id, column_type = "1", "cleaning"
    i = 0
    build_data_inst({data_id: df})

    cfg = {"col": "foo", "cleaners": ["drop_numbers", "space_vals_to_empty"]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: sum(col == "") == 1 and col.values[0] == "ab")


@pytest.mark.unit
@pytest.mark.parametrize(
    "cleaner,expected",
    [
        ("space_vals_to_empty", ["", "New York", "a" + ZERO_WIDTH_SPACE + "b"]),
        ("hidden_chars", ["  ", "New York", "ab"]),
    ],
)
def test_cleaners_keep_other_characters(cleaner, expected):
    df = pd.DataFrame(dict(foo=["  ", "New York", "a" + ZERO_WIDTH_SPACE + "b"]))
    build_data_inst({"1": df})

    cfg = {"col": "foo", "cleaners": [cleaner]}
    builder = ColumnBuilder("1", "cleaning", "Col", cfg)
    verify_builder(builder, lambda col: list(col) == expected)

    scope = dict(s=df["foo"])
    exec("\n".join(clean_code(cleaner, {})), scope)
    assert list(scope["s"]) == expected


def run_hidden_chars(vals, dtype):
    df = pd.DataFrame(dict(foo=pd.Series(vals, dtype=dtype)))
    build_data_inst({"1": df})
    cfg = {"col": "foo", "cleaners": ["hidden_chars"]}
    cleaned = ColumnBuilder("1", "cleaning", "Col", cfg).build_column()

    # the exported code has the same result
    scope = dict(s=df["foo"])
    exec("\n".join(clean_code("hidden_chars", {})), scope)
    assert list(scope["s"]) == list(cleaned)
    return list(cleaned)


@pytest.mark.unit
@pytest.mark.parametrize("dtype", [None, object])
def test_hidden_chars_keeps_visible_chars(dtype):
    assert run_hidden_chars(VISIBLE_CHARS, dtype) == VISIBLE_CHARS

    # zero-width joiners in an emoji and in a Persian word
    vals = [
        six.u("\U0001f469\u200d\U0001f4bb"),
        six.u("\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645"),
    ]
    assert run_hidden_chars(vals, dtype) == vals


@pytest.mark.unit
@pytest.mark.parametrize("dtype", [None, object])
def test_hidden_chars_removes_control_and_format_chars(dtype):
    chars = "\x00 \x07 \x1b \x7f \u200b \u200e \u202e \u2060 \ufeff"
    if six.PY3:
        chars += " \x80 \x9f \xad"
    vals = [six.u("caf\u00e9") + char + "\tb" for char in six.u(chars).split(" ")]
    expected = [six.u("caf\u00e9\tb")] * len(vals)
    assert run_hidden_chars(vals, dtype) == expected


@pytest.mark.unit
def test_replace_hyphen_exported_code():
    vals, expected = ["a-b", "g--h"], ["a b", "g h"]
    if six.PY3:
        vals, expected = vals + ["c—d–e−f"], expected + ["c—d–e f"]
    df = pd.DataFrame(dict(foo=vals))
    build_data_inst({"1": df})
    cfg = {"col": "foo", "cleaners": ["replace_hyphen_w_space"]}
    builder = ColumnBuilder("1", "cleaning", "Col", cfg)
    verify_builder(builder, lambda col: list(col) == expected)

    scope = dict(df=df.copy(), pd=pd)
    exec("\n".join(builder.build_code()), scope)
    assert list(scope["df"]["Col"]) == expected


@pytest.mark.unit
@pytest.mark.parametrize(
    "cleaners",
    [[cleaner["value"]] for cleaner in get_cleaner_configs()]
    + [[cleaner["value"] for cleaner in get_cleaner_configs()]],
    ids=lambda cleaners: cleaners[0] if len(cleaners) == 1 else "all",
)
@pytest.mark.parametrize("missing", [[], [None], [np.nan]], ids=str)
def test_exported_code(cleaners, missing, monkeypatch):
    # nltk and its data aren't needed to check that the exported code does the same as the cleaner
    nltk = mock.MagicMock()
    nltk.corpus.stopwords.words.return_value = ["do"]
    nltk.tokenize.word_tokenize.side_effect = lambda value: value.split()
    monkeypatch.setitem(sys.modules, "nltk", nltk)

    vals = ["Aa  do do, it's b-c 12.5 x_y", "  ", "BBerlin!"]
    if six.PY3:
        vals.append("café — 東京")
    df = pd.DataFrame(dict(foo=vals + missing))
    build_data_inst({"1": df})
    cfg = dict(col="foo", cleaners=cleaners, stopwords=["do", "it's"], caseType="upper")
    builder = ColumnBuilder("1", "cleaning", "Col", cfg)

    scope = dict(df=df.copy(), pd=pd)
    exec("\n".join(builder.build_code()), scope)
    output = builder.build_column()
    pd.testing.assert_series_equal(scope["df"]["Col"], output, check_names=False)
    # missing values stay missing & don't change the other values
    assert list(output.isnull()) == [False] * len(vals) + [True] * len(missing)
    build_data_inst({"1": df.head(len(vals))})
    assert list(output)[: len(vals)] == list(builder.build_column())
