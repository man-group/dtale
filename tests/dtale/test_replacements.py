import json

import numpy as np
import pandas as pd
import pytest
import sklearn as skl
from six import PY3

from dtale.column_replacements import ColumnReplacement
from dtale.utils import parse_version
from dtale.pandas_util import is_pandas3
from tests.dtale.test_views import app
from tests.dtale import build_data_inst, build_dtypes


def replacements_data():
    return pd.DataFrame.from_dict(
        {
            "a": ["a", "UNknown", "b"],
            "b": ["", " ", " - "],
            "c": [1, "", 3],
            "d": [1.1, np.nan, 3],
            "e": ["a", np.nan, "b"],
        }
    )


def verify_builder(builder, checker):
    checker(builder.build_replacements())
    assert builder.build_code()


@pytest.mark.unit
def test_spaces(unittest):
    df = replacements_data()
    data_id, replacement_type = "1", "spaces"
    build_data_inst({data_id: df})

    builder = ColumnReplacement(data_id, "b", replacement_type, {})
    verify_builder(
        builder, lambda col: unittest.assertEqual(list(col.values), ["", np.nan, " - "])
    )

    builder = ColumnReplacement(data_id, "b", replacement_type, {"value": "blah"})
    verify_builder(
        builder, lambda col: unittest.assertEqual(list(col.values), ["", "blah", " - "])
    )


@pytest.mark.unit
def test_string(unittest):
    df = replacements_data()
    data_id, replacement_type = "1", "strings"
    build_data_inst({data_id: df})

    cfg = {"value": "unknown", "ignoreCase": True, "isChar": False}
    builder = ColumnReplacement(data_id, "a", replacement_type, cfg)
    verify_builder(
        builder, lambda col: unittest.assertEqual(list(col.values), ["a", np.nan, "b"])
    )

    cfg = {"value": "unknown", "ignoreCase": False, "isChar": False}
    builder = ColumnReplacement(data_id, "a", replacement_type, cfg)
    verify_builder(
        builder,
        lambda col: unittest.assertEqual(list(col.values), ["a", "UNknown", "b"]),
    )

    cfg = {
        "value": "unknown",
        "ignoreCase": True,
        "isChar": False,
        "replace": "missing",
    }
    builder = ColumnReplacement(data_id, "a", replacement_type, cfg)
    verify_builder(
        builder,
        lambda col: unittest.assertEqual(list(col.values), ["a", "missing", "b"]),
    )

    cfg = {"value": "-", "ignoreCase": True, "isChar": True}
    builder = ColumnReplacement(data_id, "b", replacement_type, cfg)
    verify_builder(
        builder, lambda col: unittest.assertEqual(list(col.values), ["", " ", np.nan])
    )

    cfg = {"value": "-", "ignoreCase": True, "isChar": True, "replace": "missing"}
    builder = ColumnReplacement(data_id, "b", replacement_type, cfg)
    verify_builder(
        builder,
        lambda col: unittest.assertEqual(list(col.values), ["", " ", "missing"]),
    )


@pytest.mark.unit
def test_value(unittest):
    df = replacements_data()
    data_id, replacement_type = "1", "value"
    build_data_inst({data_id: df})

    cfg = [dict(value="nan", type="raw", replace="for test")]
    builder = ColumnReplacement(data_id, "e", replacement_type, cfg)
    verify_builder(
        builder,
        lambda col: unittest.assertEqual(list(col.values), ["a", "for test", "b"]),
    )

    cfg = [
        dict(value="nan", type="raw", replace="for test"),
        dict(value="a", type="raw", replace="d"),
    ]
    builder = ColumnReplacement(data_id, "e", replacement_type, cfg)
    verify_builder(
        builder,
        lambda col: unittest.assertEqual(list(col.values), ["d", "for test", "b"]),
    )

    cfg = [dict(value="nan", type="agg", replace="median")]
    builder = ColumnReplacement(data_id, "d", replacement_type, cfg)
    verify_builder(
        builder, lambda col: unittest.assertEqual(list(col.values), [1.1, 2.05, 3])
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "cfg,expected",
    [
        ([dict(value=1, type="col", replace="b")], [10, 2, 0, np.nan]),
        ([dict(value=0, type="col", replace="b")], [1, 2, 30, np.nan]),
        ([dict(value="nan", type="col", replace="b")], [1, 2, 0, 40]),
        (
            [
                dict(value=1, type="col", replace="b"),
                dict(value=2, type="col", replace="c"),
            ],
            [10, 200, 0, np.nan],
        ),
        (
            [
                dict(value=1, type="raw", replace=9),
                dict(value=2, type="col", replace="c"),
            ],
            [9, 200, 0, np.nan],
        ),
        ([dict(value="nan", type="agg", replace="max")], [1, 2, 0, 2]),
        ([dict(value=0, type="raw", replace=5)], [1, 2, 5, np.nan]),
    ],
)
def test_value_result_and_code(cfg, expected):
    df = pd.DataFrame(
        dict(a=[1, 2, 0, np.nan], b=[10, 20, 30, 40], c=[100, 200, 300, 400])
    )
    build_data_inst({"1": df})
    builder = ColumnReplacement("1", "a", "value", cfg)
    np.testing.assert_array_equal(builder.build_replacements(), expected)

    # the exported code has to give the same result
    exported = dict(df=df.copy(), np=np, pd=pd)
    exec(builder.build_code(), exported)
    np.testing.assert_array_equal(exported["df"]["a"], expected)


@pytest.mark.unit
def test_value_agg_nan():
    build_data_inst({"1": pd.DataFrame(dict(a=[np.nan, np.nan]))})
    cfg = [dict(value="nan", type="agg", replace="max")]
    with pytest.raises(Exception, match="the aggregation, max, on a resulted in nan"):
        ColumnReplacement("1", "a", "value", cfg).build_replacements()


@pytest.mark.unit
def test_number_value(unittest):
    df = pd.DataFrame(
        {
            "year": [
                1992.0,
                2005.0,
                2011.0,
                0.0,
                2008.0,
                1999.0,
                1983.0,
                2010.0,
                0.0,
                2002.0,
            ]
        }
    )
    data_id, replacement_type = "1", "value"
    build_data_inst({data_id: df})

    cfg = [dict(value=0, type="raw", replace="nan")]
    builder = ColumnReplacement(data_id, "year", replacement_type, cfg)
    verify_builder(
        builder, lambda col: unittest.assertEqual(np.isnan(col.values[-2]), True)
    )


@pytest.mark.skipif(
    parse_version(skl.__version__) < parse_version("0.21.0"),
    reason="requires scikit-learn 0.21.0",
)
def test_iterative_imputers(unittest):
    df = replacements_data()
    data_id, replacement_type = "1", "imputer"
    build_data_inst({data_id: df})

    cfg = {"type": "iterative"}
    builder = ColumnReplacement(data_id, "d", replacement_type, cfg)
    verify_builder(
        builder, lambda col: unittest.assertEqual(list(col.values), [1.1, 2.05, 3])
    )


@pytest.mark.skipif(
    parse_version(skl.__version__) < parse_version("0.22.0"),
    reason="requires scikit-learn 0.22.0",
)
def test_knn_imputers(unittest):
    df = replacements_data()
    data_id, replacement_type = "1", "imputer"
    build_data_inst({data_id: df})

    cfg = {"type": "knn", "n_neighbors": 3}
    builder = ColumnReplacement(data_id, "d", replacement_type, cfg)
    verify_builder(
        builder, lambda col: unittest.assertEqual(list(col.values), [1.1, 2.05, 3])
    )


@pytest.mark.skipif(
    parse_version(skl.__version__) < parse_version("0.20.0"),
    reason="requires scikit-learn 0.20.0",
)
def test_simple_imputers(unittest):
    df = replacements_data()
    data_id, replacement_type = "1", "imputer"
    build_data_inst({data_id: df})

    cfg = {"type": "simple"}
    builder = ColumnReplacement(data_id, "d", replacement_type, cfg)
    verify_builder(
        builder, lambda col: unittest.assertEqual(list(col.values), [1.1, 2.05, 3])
    )


@pytest.mark.unit
def test_view(unittest):
    from dtale.views import build_dtypes_state
    import dtale.global_state as global_state

    global_state.clear_store()
    df = replacements_data()
    with app.test_client() as c:
        data = {c.port: df}
        dtypes = {c.port: build_dtypes_state(df)}
        build_data_inst(data)
        build_dtypes(dtypes)
        resp = c.get(
            "/dtale/build-replacement/{}".format(c.port),
            query_string=dict(type="not_implemented", name="test", cfg=json.dumps({})),
        )
        response_data = resp.json
        assert (
            response_data["error"]
            == "'not_implemented' replacement not implemented yet!"
        )

        params = dict(
            type="value",
            col="e",
            name="a",
            cfg=json.dumps([dict(value="nan", type="raw", replace="for test")]),
        )
        resp = c.get("/dtale/build-replacement/{}".format(c.port), query_string=params)
        response_data = resp.json
        assert response_data["error"] == "A column named 'a' already exists!"

        params = dict(
            type="value",
            col="e",
            name="e2",
            cfg=json.dumps([dict(value="nan", type="raw", replace="for test")]),
        )
        c.get("/dtale/build-replacement/{}".format(c.port), query_string=params)
        unittest.assertEqual(list(data[c.port]["e2"].values), ["a", "for test", "b"])
        dtypes = global_state.get_dtypes(c.port)
        assert dtypes[-1]["name"] == "e2"
        if is_pandas3():
            assert dtypes[-1]["dtype"] == "string"
        else:
            assert dtypes[-1]["dtype"] == "string" if PY3 else "mixed"
        assert not dtypes[-1]["hasMissing"]

        del params["name"]
        c.get("/dtale/build-replacement/{}".format(c.port), query_string=params)
        dtypes = global_state.get_dtypes(c.port)
        unittest.assertEqual(list(data[c.port]["e"].values), ["a", "for test", "b"])
        e_dtype = next((d for d in dtypes if d["name"] == "e"))
        assert not e_dtype["hasMissing"]
