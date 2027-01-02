import numpy as np
import pandas as pd
import pytest
import sklearn as skl
from numpy.random import randn
from six import PY3

import dtale.pandas_util as pandas_util

from dtale.column_builders import ColumnBuilder, ZERO_STD_ERROR
from dtale.utils import parse_version
from tests.dtale import build_data_inst


def verify_builder(builder, checker):
    assert checker(builder.build_column())
    assert builder.build_code()


@pytest.mark.unit
def test_random():
    def _data():
        for i in range(100):
            a = i % 5
            b = i % 3
            c = i % 4
            yield dict(a=a, b=b, c=c, i=i)

    df = pd.DataFrame(list(_data()))
    data_id, column_type = "1", "random"
    i = 0
    build_data_inst({data_id: df})

    cfg = {"col": "i", "type": "float", "low": 0, "high": 5}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: sum((col < 0) | (col > 5)) == 0)


@pytest.mark.unit
@pytest.mark.parametrize("exported", [False, True], ids=["builder", "code"])
@pytest.mark.parametrize(
    "start,end,business_days,expected",
    [
        ("2024-01-05", "2024-01-05", False, ["2024-01-05"]),
        ("2024-01-05", "2024-01-06", False, ["2024-01-05", "2024-01-06"]),
        ("2024-01-05", "2024-01-07", True, ["2024-01-05"]),
    ],
)
def test_random_dates_include_last_eligible_day(
    start, end, business_days, expected, exported
):
    df = pd.DataFrame({"x": range(128)}, index=range(100, 228))
    build_data_inst({"1": df})
    cfg = {"type": "date", "start": start, "end": end, "businessDay": business_days}
    builder = ColumnBuilder("1", "random", "date_sample", cfg)

    state = np.random.get_state()
    try:
        np.random.seed(42)
        if exported:
            scope = {"df": df.copy(), "pd": pd}
            exec(builder.build_code(), scope)
            result = scope["df"]["date_sample"]
        else:
            result = builder.build_column()
    finally:
        np.random.set_state(state)

    assert result.index.equals(df.index)
    assert set(result) == set(pd.to_datetime(expected))


@pytest.mark.unit
def test_transform():
    def _data():
        for i in range(100):
            a = i % 5
            b = i % 3
            c = i % 4
            yield dict(a=a, b=b, c=c, i=i)

    df = pd.DataFrame(list(_data()))

    aggs = [
        "count",
        "nunique",
        "sum",
        "first",
        "last",
        "median",
        "min",
        "max",
        "std",
        "var",
        "prod",
    ]
    if not pandas_util.is_pandas2():
        aggs.append("mad")
    data_id, column_type = "1", "transform"
    i = 0
    build_data_inst({data_id: df})

    cfg = {"col": "i", "group": ["a"], "agg": "mean"}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(
        builder, lambda col: col.values[0] == 47.5 and col.values[-1] == 51.5
    )

    for agg in aggs:
        cfg["agg"] = agg
        builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
        verify_builder(builder, lambda col: len(col[col.isnull()]) == 0)


@pytest.mark.unit
def test_winsorize():
    def _data():
        for i in range(100):
            a = i % 5
            b = i % 3
            c = i % 4
            yield dict(a=a, b=b, c=c, i=i)

    df = pd.DataFrame(list(_data()))
    data_id, column_type = "1", "winsorize"
    i = 0
    build_data_inst({data_id: df})

    cfg = {"col": "i", "inclusive": [True, False], "limits": [0.1, 0.1]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.sum() == 4950)

    cfg = {"col": "i", "group": ["b"], "limits": [0.1, 0.1]}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.sum() == 4950)

    cfg = {"col": "i"}
    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), cfg)
    verify_builder(builder, lambda col: col.sum() == 4950)


@pytest.mark.unit
def test_winsorize_missing_values():
    values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 100.0, np.nan, np.nan]
    expected = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 8.0, 8.0, np.nan, np.nan]
    missing = [np.nan] * len(values)
    df = pd.DataFrame(
        dict(a=values + missing, b=["x"] * len(values) + ["y"] * len(values))
    )
    build_data_inst({"1": df})

    for group in [None, ["b"]]:
        cfg = {"col": "a", "group": group, "limits": [0.0, 0.2]}
        builder = ColumnBuilder("1", "winsorize", "Col", cfg)
        verify_builder(
            builder,
            lambda col: np.array_equal(
                col.fillna(-1), pd.Series(expected + missing).fillna(-1)
            ),
        )
        scope = dict(pd=pd, df=df)
        exec(builder.build_code()[0], scope)
        pd.testing.assert_series_equal(scope["winsorized_data"], builder.build_column())


@pytest.mark.unit
def test_zscore_normalize():
    def _data():
        for i in range(100):
            yield dict(a=1, i=i)

    df = pd.DataFrame(list(_data()))

    data_id, column_type = "1", "zscore_normalize"
    i = 0
    build_data_inst({data_id: df})

    builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), {"col": "i"})
    verify_builder(builder, lambda col: col.sum() == 4.440892098500626e-16)

    with pytest.raises(BaseException) as error:
        builder = ColumnBuilder(data_id, column_type, "Col{}".format(++i), {"col": "a"})
        builder.build_column()
        assert ZERO_STD_ERROR in str(error.value)


@pytest.mark.unit
def test_cumsum():
    def _data():
        for i in range(100):
            yield dict(a=1, i=i)

    df = pd.DataFrame(list(_data()))

    data_id, column_type = "1", "cumsum"
    build_data_inst({data_id: df})

    builder = ColumnBuilder(data_id, column_type, "_cumsum", {"cols": ["i"]})
    verify_builder(builder, lambda col: col["i_cumsum"].max() == 4950)


@pytest.mark.unit
@pytest.mark.parametrize("custom_data", [dict(rows=1000, cols=3)], indirect=True)
def test_cumsum_groupby(custom_data):
    data_id, column_type = "1", "cumsum"
    build_data_inst({data_id: custom_data})

    builder = ColumnBuilder(
        data_id, column_type, "_cumsum", {"cols": ["int_val"], "group": ["security_id"]}
    )
    verify_builder(builder, lambda col: col["int_val_cumsum"].max() > 0)


@pytest.mark.unit
def test_substring():
    df = pd.DataFrame(dict(a=["aaaaa", "bbbbbbb", "ccccccccc"]))

    data_id, column_type = "1", "substring"
    build_data_inst({data_id: df})

    builder = ColumnBuilder(
        data_id, column_type, "Col1", {"col": "a", "start": 0, "end": 3}
    )
    verify_builder(builder, lambda col: list(col.values) == ["aaa", "bbb", "ccc"])

    builder = ColumnBuilder(
        data_id, column_type, "Col1", {"col": "a", "start": 5, "end": 6}
    )
    verify_builder(builder, lambda col: list(col.values) == ["", "b", "c"])


@pytest.mark.unit
def test_splitting():
    df = pd.DataFrame(dict(a=["a,a,a"]))

    data_id, column_type = "1", "split"
    build_data_inst({data_id: df})

    builder = ColumnBuilder(
        data_id, column_type, "a_split", {"col": "a", "delimiter": ","}
    )

    def _test(col):
        assert list(col.columns) == ["a_split_0", "a_split_1", "a_split_2"]
        return list(col.loc[0, :].values) == ["a", "a", "a"]

    verify_builder(builder, _test)


@pytest.mark.unit
def test_string():
    df = pd.DataFrame(dict(a=[1], b=[2], c=["a"], d=[True]))
    data_id, column_type = "1", "string"
    build_data_inst({data_id: df})

    cfg = {"cols": list(df.columns), "joinChar": "-"}
    builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
    verify_builder(builder, lambda col: col.values[-1] == "1-2-a-True")


@pytest.mark.unit
def test_string_w_missing_values():
    # pandas 3 keeps missing values as NaN through astype("str"), which used to break the join
    df = pd.DataFrame({"a": ["x", np.nan], "b": [1.5, np.nan]})
    data_id, column_type = "1", "string"
    build_data_inst({data_id: df})

    cfg = {"cols": ["a", "b"], "joinChar": "-"}
    builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
    verify_builder(builder, lambda col: list(col.values) == ["x-1.5", "nan-nan"])


@pytest.mark.unit
def test_similarity():
    df = pd.DataFrame(dict(a=["a", "b", "c"], b=["d", "d", "d"]))
    data_id, column_type = "1", "similarity"
    build_data_inst({data_id: df})

    cfg = {"left": "a", "right": "b", "algo": "levenshtein", "normalized": False}
    builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
    verify_builder(builder, lambda col: col.values[-1] == 1)

    cfg = {"left": "a", "right": "b", "algo": "levenshtein", "normalized": True}
    builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
    verify_builder(builder, lambda col: col.values[-1] == 1)

    cfg = {
        "left": "a",
        "right": "b",
        "algo": "damerau-leveneshtein",
        "normalized": False,
    }
    builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
    verify_builder(builder, lambda col: col.values[-1] == 1)

    cfg = {
        "left": "a",
        "right": "b",
        "algo": "damerau-leveneshtein",
        "normalized": True,
    }
    builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
    verify_builder(builder, lambda col: col.values[-1] == 1)

    cfg = {"left": "a", "right": "b", "algo": "jaro-winkler"}
    builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
    verify_builder(builder, lambda col: col.values[-1] == 1)

    if PY3:
        cfg = {
            "left": "a",
            "right": "b",
            "algo": "jaccard",
            "k": "4",
            "normalized": False,
        }
        builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
        verify_builder(builder, lambda col: col.values[-1] == 1)

        cfg = {
            "left": "a",
            "right": "b",
            "algo": "jaccard",
            "k": "4",
            "normalized": True,
        }
        builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
        verify_builder(builder, lambda col: col.values[-1] == 1)


@pytest.mark.unit
def test_standardize():
    df = pd.DataFrame(dict(a=randn(1000)))
    data_id, column_type = "1", "standardize"
    build_data_inst({data_id: df})

    if parse_version(skl.__version__) >= parse_version("0.20.0"):
        cfg = {"col": "a", "algo": "power"}
        builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
        verify_builder(builder, lambda col: col.isnull().sum() == 0)

    if parse_version(skl.__version__) >= parse_version("0.19.0"):
        cfg = {"col": "a", "algo": "quantile"}
        builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
        verify_builder(builder, lambda col: col.isnull().sum() == 0)

    if parse_version(skl.__version__) >= parse_version("0.17.0"):
        cfg = {"col": "a", "algo": "robust"}
        builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
        verify_builder(builder, lambda col: col.isnull().sum() == 0)


@pytest.mark.unit
def test_encoder():
    df = pd.DataFrame(
        {"car": ["Honda", "Benze", "Ford", "Honda", "Benze", "Ford", np.nan]}
    )
    data_id, column_type = "1", "encoder"
    build_data_inst({data_id: df})

    cfg = {"col": "car", "algo": "one_hot"}
    builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
    verify_builder(
        builder,
        lambda col: all(
            [col[c].isnull().sum() == 0 for c in ["car_Ford", "car_Honda"]]
        ),
    )

    if parse_version(skl.__version__) >= parse_version("0.20.0"):
        cfg = {"col": "car", "algo": "ordinal"}
        builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
        verify_builder(builder, lambda col: col.isnull().sum() == 0)

    if parse_version(skl.__version__) >= parse_version("0.12.0"):
        cfg = {"col": "car", "algo": "label"}
        builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
        verify_builder(builder, lambda col: col.isnull().sum() == 0)

    if parse_version(skl.__version__) >= parse_version("0.13.0"):
        cfg = {"col": "car", "algo": "feature_hasher", "n": 1}
        builder = ColumnBuilder(data_id, column_type, "Col1", cfg)
        verify_builder(builder, lambda col: col["car_0"].isnull().sum() == 0)


@pytest.mark.unit
def test_diff():
    df = pd.DataFrame({"A": [9, 4, 2, 1]})
    data_id, column_type = "1", "diff"
    build_data_inst({data_id: df})

    cfg = {"col": "A", "periods": "1"}
    builder = ColumnBuilder(data_id, column_type, "dA", cfg)
    verify_builder(builder, lambda col: col.isnull().sum() == 1 and col.sum() == -8)


@pytest.mark.unit
def test_data_slope():
    df = pd.DataFrame({"entity": [5, 7, 5, 5, 5, 6, 3, 2, 0, 5]})
    data_id, column_type = "1", "data_slope"
    build_data_inst({data_id: df})

    cfg = {"col": "entity"}
    builder = ColumnBuilder(data_id, column_type, "entity_data_slope", cfg)
    verify_builder(builder, lambda col: col.sum() == 35)


@pytest.mark.unit
def test_data_slope_with_unequal_steps():
    df = pd.DataFrame({"val": [1, 2, 4, 7, 5, 1, 1, 1.5, 9]})
    data_id, column_type = "1", "data_slope"
    build_data_inst({data_id: df})

    builder = ColumnBuilder(data_id, column_type, "val_data_slope", {"col": "val"})
    verify_builder(builder, lambda col: list(col) == [1, 1, 1, 1, 2, 2, 3, 4, 4])


@pytest.mark.unit
def test_rolling(rolling_data):
    import dtale.views as views

    df, _ = views.format_data(rolling_data)
    data_id, column_type = "1", "rolling"
    build_data_inst({data_id: df})

    cfg = {"col": "0", "comp": "mean", "window": "5", "min_periods": 1}
    builder = ColumnBuilder(data_id, column_type, "0_rolling_mean", cfg)
    verify_builder(builder, lambda col: col.isnull().sum() == 0)

    cfg = {
        "col": "0",
        "comp": "mean",
        "window": "5",
        "min_periods": 1,
        "on": "date",
        "center": True,
    }
    builder = ColumnBuilder(data_id, column_type, "0_rolling_mean", cfg)
    verify_builder(builder, lambda col: col.isnull().sum() == 0)


@pytest.mark.unit
def test_exponential_smoothing(rolling_data):
    import dtale.views as views

    df, _ = views.format_data(rolling_data)
    data_id, column_type = "1", "exponential_smoothing"
    build_data_inst({data_id: df})

    cfg = {"col": "0", "alpha": 0.3}
    builder = ColumnBuilder(data_id, column_type, "0_exp_smooth", cfg)
    verify_builder(builder, lambda col: col.isnull().sum() == 0)


@pytest.mark.unit
def test_exponential_smoothing_with_missing_values():
    df = pd.DataFrame({"val": [np.nan, 1, np.nan, 4, 2, np.nan]})
    data_id, column_type = "1", "exponential_smoothing"
    build_data_inst({data_id: df})

    cfg = {"col": "val", "alpha": 0.5}
    builder = ColumnBuilder(data_id, column_type, "val_exp_smooth", cfg)
    output = builder.build_column()
    assert pd.isnull(output[0])
    assert list(output[1:]) == [1, 1, 2.5, 2.25, 2.25]


@pytest.mark.skipif(
    not pandas_util.check_pandas_version("0.24.0"),
    reason="requires pandas 0.24.0 or higher",
)
def test_shift(rolling_data):
    import dtale.views as views

    df, _ = views.format_data(rolling_data)
    data_id, column_type = "1", "shift"
    build_data_inst({data_id: df})

    cfg = {"col": "0", "periods": 3, "fillValue": -1, "dtype": "int64"}
    builder = ColumnBuilder(data_id, column_type, "0_shift", cfg)

    def verify(col):
        assert col.isnull().sum() == 0
        return col.values[2] == -1

    verify_builder(builder, verify)


@pytest.mark.unit
def test_expanding():
    import dtale.views as views

    df, _ = views.format_data(pd.DataFrame({"B": [0, 1, 2, np.nan, 4]}))
    data_id, column_type = "1", "expanding"
    build_data_inst({data_id: df})

    cfg = {"col": "B", "periods": 2, "agg": "sum"}
    builder = ColumnBuilder(data_id, column_type, "B_expanding", cfg)

    def verify(col):
        assert col.isnull().sum() == 1
        return list(col.dropna().values) == [1.0, 3.0, 3.0, 7.0]

    verify_builder(builder, verify)


@pytest.mark.unit
def test_concatenate():
    df = pd.DataFrame(dict(a=["a"], b=["b"]))

    data_id, column_type = "1", "concatenate"
    build_data_inst({data_id: df})

    cfg = dict(left=dict(col="a"), right=dict(col="b"))
    builder = ColumnBuilder(data_id, column_type, "a_b", cfg)
    verify_builder(builder, lambda col: col.values[0] == "ab")

    cfg = dict(left=dict(col="a"), right=dict(val="b"))
    builder = ColumnBuilder(data_id, column_type, "a_b2", cfg)
    verify_builder(builder, lambda col: col.values[0] == "ab")


@pytest.mark.unit
def test_replace():
    import dtale.views as views

    df, _ = views.format_data(pd.DataFrame({"A": ["foo_bar"]}))
    data_id, column_type = "1", "replace"
    build_data_inst({data_id: df})

    cfg = {"col": "A", "search": "_bar", "replacement": "_baz"}
    builder = ColumnBuilder(data_id, column_type, "A_replace", cfg)
    verify_builder(builder, lambda col: col.values[0] == "foo_baz")


@pytest.mark.unit
@pytest.mark.parametrize(
    "cfg,counts",
    [
        # the two bins in the middle are empty
        (dict(operation="cut", bins="4"), [4, 0, 0, 1]),
        (dict(operation="cut", bins="4", labels="a,b,it's,d"), [4, 0, 0, 1]),
        (dict(operation="qcut", bins="2"), [3, 2]),
        (dict(operation="qcut", bins="2", labels="1,2"), [3, 2]),
    ],
)
def test_bins(cfg, counts):
    df = pd.DataFrame(dict(a=[1, 2, 3, 4, 100, np.nan]))
    data_id = "1"
    build_data_inst({data_id: df})
    builder = ColumnBuilder(data_id, "bins", "b", dict(col="a", **cfg))
    column = builder.build_column()

    # the counts of the tester match its labels and the values of the new column
    test_counts, labels = builder.builder.build_test(df)
    assert test_counts == counts
    assert [int((column == label).sum()) for label in labels] == counts

    # the exported code creates the same column
    scope = dict(df=df.copy(), pd=pd)
    exec(builder.build_code(), scope)
    pd.testing.assert_series_equal(scope["df"]["b"], column)
