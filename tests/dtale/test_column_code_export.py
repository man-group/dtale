# coding=utf-8
"""The exported code of created columns & replacements has to build what is shown in the grid."""

import json

import numpy as np
import pandas as pd
import pytest
from six import PY3

import dtale.global_state as global_state
import dtale.pandas_util as pandas_util
from dtale.app import build_app
from dtale.column_builders import ShiftBuilder

app = build_app(url="http://localhost:40000")


def source_data():
    return pd.DataFrame(
        dict(
            i=[1, 2, 3, 4, 5, 6],
            f=[1.5, np.nan, 3.0, 2.0, 8.0, 9.0],
            g=[1.0, 2.0, 4.0, 7.0, 5.0, 6.0],
            s=["a b", "B, c c", "n12", "it's \\n", "x\U0001f600y", " "],
            t=["ab", "ab", "cd", "cd", "ef", "ab"],
            num=["1", "2", "3", "4", "5", "6"],
            hexes=["0x1", "0xa", "0x2", "0x3", "0x4", "0x5"],
            mixed=[True, "true", "FALSE", np.nan, "x", 1],
            d=pd.date_range("20260130 13:00", periods=6, freq="20D"),
            d2=pd.date_range("20260101", periods=6),
            b=[True, False, True, True, False, False],
            ymd=[20260101, 20260102, 20260103, 20260104, 20260105, 20260106],
        )
    )


def startup():
    from dtale.views import startup

    global_state.clear_store()
    return startup(data=source_data(), ignore_duplicate=True)._data_id


def export_data(client, data_id):
    code = client.get("/dtale/code-export/{}".format(data_id)).get_json()["code"]
    scope = dict(df=source_data())
    exec(code, scope)
    return scope["df"]


def assert_same_data(output, expected):
    # python 2.7 mixes str & unicode in the column names
    pd.testing.assert_frame_equal(
        output, expected, check_like=True, check_column_type=PY3
    )


def conversion(col, to, from_type, **kwargs):
    return "type_conversion", dict(kwargs, col=col, to=to, **{"from": from_type})


BUILDERS = [
    ("numeric", dict(left=dict(col="i"), right=dict(val="2"), operation="divide")),
    ("string", dict(cols=["s", "i"], joinChar="'")),
    ("string", dict(cols=["s", "i"], joinChar="\U0001f600")),
    ("concatenate", dict(left=dict(col="s"), right=dict(val="it's"))),
    ("concatenate", dict(left=dict(val="\\\U0001f600"), right=dict(col="s"))),
    ("concatenate", dict(left=dict(col="i"), right=dict(col="t"))),
    ("datetime", dict(col="d", property="month")),
    ("datetime", dict(col="d", conversion="month_start")),
    ("datetime", dict(col="d", conversion="quarter_end")),
    ("datetime", dict(col="d", timeDifference="col", timeDifferenceCol="d2")),
    ("bins", dict(col="g", operation="cut", bins="3")),
    ("bins", dict(col="g", operation="qcut", bins="2", labels="lo,\\\U0001f600")),
    conversion("num", "int", "string"),
    conversion("num", "float", "string"),
    conversion("hexes", "int", "string"),
    conversion("hexes", "float", "string"),
    conversion("t", "category", "string"),
    conversion("ymd", "date", "int64", unit="YYYYMMDD"),
    conversion("i", "hex", "int64"),
    conversion("i", "float", "int64"),
    conversion("i", "bool", "int64", cfg=dict(equals=dict(active=True, value="1"))),
    conversion("g", "hex", "float64"),
    conversion("g", "int", "float64"),
    conversion("d", "int", "datetime64[ns]", unit="YYYYMMDD"),
    conversion("d", "int", "datetime64[ns]", unit="ms"),
    conversion("d", "str", "datetime64[ns]", fmt="%d/%m/%Y"),
    conversion("b", "int", "bool"),
    conversion("mixed", "bool", "mixed"),
    conversion("mixed", "float", "mixed"),
    ("transform", dict(col="g", group=["t"], agg="mean")),
    ("winsorize", dict(col="g", limits=[0.2, 0.2])),
    ("winsorize", dict(col="g", group=["t"], limits=[0.4, 0.4])),
    ("zscore_normalize", dict(col="g")),
    ("similarity", dict(left="s", right="t", algo="levenshtein", normalized=True)),
    ("similarity", dict(left="s", right="t", algo="damerau-leveneshtein")),
    ("similarity", dict(left="s", right="t", algo="jaro-winkler")),
    ("similarity", dict(left="s", right="t", algo="jaccard", k="2", normalized=True)),
    ("standardize", dict(col="g", algo="robust")),
    ("encoder", dict(col="t", algo="one_hot")),
    ("encoder", dict(col="t", algo="ordinal")),
    ("encoder", dict(col="t", algo="label")),
    ("encoder", dict(col="t", algo="feature_hasher", n="2")),
    ("diff", dict(col="f", periods="2")),
    ("data_slope", dict(col="g")),
    ("rolling", dict(col="f", comp="mean", window="2", min_periods="1")),
    ("rolling", dict(col="g", comp="sum", window="2", on="d")),
    ("exponential_smoothing", dict(col="g", alpha=0.5)),
    ("exponential_smoothing", dict(col="f", alpha=0.5)),
    ("cumsum", dict(cols=["i", "g"])),
    ("cumsum", dict(cols=["i", "g"], group=["t"])),
    ("shift", dict(col="i", periods=2, dtype="int64")),
    ("shift", dict(col="t", periods=1, fillValue="it's", dtype="string")),
    ("shift", dict(col="t", periods=1, fillValue="\\\U0001f600", dtype="string")),
    ("shift", dict(col="i", periods=-1, fillValue="0", dtype="int64")),
    ("shift", dict(col="i", periods=1, fillValue="0.5", dtype="int64")),
    ("shift", dict(col="f", periods=1, fillValue="1.5", dtype="float64")),
    ("shift", dict(col="f", periods=1, fillValue="", dtype="float64")),
    ("shift", dict(col="b", periods=1, fillValue="false", dtype="bool")),
    ("shift", dict(col="d", periods=1, fillValue="20260101", dtype="datetime64")),
    ("expanding", dict(col="f", periods=2, agg="mean")),
    ("expanding", dict(col="g", agg="sum")),
    ("substring", dict(col="s", start=0, end=2)),
    ("substring", dict(col="s", start=1, end=3)),
    ("split", dict(col="s", delimiter=" ")),
    ("split", dict(col="s", delimiter="'")),
    ("split", dict(col="s", delimiter="\U0001f600")),
] + [
    (
        "replace",
        dict(col=col, search=search, replacement="it's", caseSensitive=case, regex=reg),
    )
    for col, search, case, reg in [
        ("t", "A", False, False),
        ("t", "a", True, False),
        ("s", r"\d+", True, True),
        ("s", "'", True, False),
        ("s", "\\", True, False),
        ("s", "\U0001f600", True, False),
    ]
]


@pytest.mark.unit
@pytest.mark.parametrize("name", ["new", "new col"])
@pytest.mark.parametrize("col_type,cfg", BUILDERS)
def test_created_column(col_type, cfg, name):
    if col_type == "replace" and not pandas_util.check_pandas_version("0.23.0"):
        pytest.skip("no regex argument")
    if cfg.get("algo") == "jaccard" and not PY3:
        pytest.skip("strsimpy does not support jaccard in python 2.7")
    with app.test_client() as c:
        data_id = startup()
        resp = c.get(
            "/dtale/build-column/{}".format(data_id),
            query_string=dict(type=col_type, name=name, cfg=json.dumps(cfg)),
        ).get_json()
        assert resp["success"], resp.get("error")
        expected = global_state.get_data(data_id)
        assert len(expected.columns) > len(source_data().columns)
        assert_same_data(export_data(c, data_id), expected)


@pytest.mark.unit
@pytest.mark.parametrize(
    "cfg",
    [
        dict(type="string"),
        dict(type="string", length="5", chars="'"),
        dict(type="int", low=1, high=2),
        dict(type="float"),
        dict(type="date", start="20260101", end="20260201"),
        dict(type="date", start="20260101", end="20260201", businessDay=True),
        dict(type="date", start="20260101", end="20260201", timestamps=True),
        dict(type="bool"),
        dict(type="choice", choices="it's"),
        dict(type="choice"),
    ],
)
def test_random_column(cfg):
    with app.test_client() as c:
        data_id = startup()
        resp = c.get(
            "/dtale/build-column/{}".format(data_id),
            query_string=dict(type="random", name="new", cfg=json.dumps(cfg)),
        ).get_json()
        assert resp["success"], resp.get("error")
        expected = global_state.get_data(data_id)["new"]
        output = export_data(c, data_id)["new"]
        assert len(output) == len(expected) and output.notnull().all()
        if cfg["type"] == "string":
            assert (output.str.len() == int(cfg.get("length", 10))).all()
        elif cfg["type"] == "date":
            assert output.between("20260101", "20260201").all()
        else:
            assert output.dtype == expected.dtype
        if "chars" in cfg or "choices" in cfg or cfg["type"] == "int":
            assert list(output) == list(expected)


@pytest.mark.unit
@pytest.mark.parametrize("name", [None, "new"])
def test_partial_replacement(name):
    cfg = dict(search="a", replacement="it's", caseSensitive=True, regex=False)
    params = dict(col="t", type="partial", cfg=json.dumps(cfg))
    if name:
        params["name"] = name
    with app.test_client() as c:
        data_id = startup()
        resp = c.get(
            "/dtale/build-replacement/{}".format(data_id), query_string=params
        ).get_json()
        assert resp["success"], resp.get("error")
        output = export_data(c, data_id)
        assert output[name or "t"][0] == "it'sb"
        assert_same_data(output, global_state.get_data(data_id))


@pytest.mark.unit
@pytest.mark.skipif(
    not pandas_util.check_pandas_version("0.24.0"), reason="no fill_value argument"
)
@pytest.mark.parametrize(
    "col,dtype,fill_value,expected",
    [
        ("i", "int64", "0", 0),
        ("f", "float64", "1.5", 1.5),
        ("b", "bool", "false", False),
        ("d", "datetime64[ns]", "20260101", pd.Timestamp("20260101")),
        ("t", "string", "0", "0"),
    ],
)
def test_shift_fill_value(col, dtype, fill_value, expected):
    cfg = dict(col=col, periods=1, fillValue=fill_value, dtype=dtype)
    output = ShiftBuilder("new", cfg).build_column(source_data())
    assert output[0] == expected
    assert output.dtype == source_data()[col].dtype


@pytest.mark.unit
def test_shift_invalid_fill_value():
    cfg = dict(col="b", periods=1, fillValue="maybe", dtype="bool")
    with pytest.raises(ValueError, match="'maybe' is not a boolean"):
        ShiftBuilder("new", cfg).build_column(source_data())


@pytest.mark.unit
def test_shift_fill_value_for_other_types():
    # types which aren't converted take the value as it was typed
    cfg = dict(col="c", periods=1, fillValue="1d", dtype="timedelta64[ns]")
    assert "fill_value='1d'" in ShiftBuilder("new", cfg).build_code()


@pytest.mark.unit
@pytest.mark.parametrize(
    "replacement_type,col,cfg",
    [
        ("spaces", "s", dict(replace="x")),
        ("spaces", "s", dict(replace="it's")),
        ("spaces", "s", dict(value="x")),
        ("strings", "s", dict(value="it's", isChar=False, ignoreCase=False)),
        ("strings", "s", dict(value="a", isChar=True, ignoreCase=True, replace="'")),
        ("strings", "s", dict(value="\\", isChar=False, ignoreCase=False)),
        ("value", "t", [dict(type="raw", value="ab", replace="it's")]),
    ],
)
def test_replacement_code(replacement_type, col, cfg):
    from dtale.column_replacements import ColumnReplacement

    data_id = startup()
    builder = ColumnReplacement(data_id, col, replacement_type, cfg)
    scope = dict(df=source_data(), pd=pd, np=np)
    exec(builder.build_code(), scope)
    pd.testing.assert_series_equal(
        scope["df"][col], builder.build_replacements(), check_names=False
    )


@pytest.mark.unit
@pytest.mark.parametrize("key", ["replace", "value"])
def test_spaces_replacement_uses_the_value_entered(key):
    from dtale.column_replacements import ColumnReplacement

    builder = ColumnReplacement(startup(), "s", "spaces", {key: "x"})
    assert builder.build_replacements()[5] == "x"


@pytest.mark.unit
@pytest.mark.parametrize("key", ["nNeighbors", "n_neighbors"])
def test_knn_imputer_uses_the_neighbors_entered(key):
    pytest.importorskip("sklearn.impute")
    from dtale.column_replacements import ColumnReplacement

    builder = ColumnReplacement(startup(), "f", "imputer", {"type": "knn", key: 3})
    assert "n_neighbors=3" in builder.build_code()
