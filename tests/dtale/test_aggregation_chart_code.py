# coding=utf-8
"""The exported code of charts with an aggregation has to build the data shown in the chart."""

import numpy as np
import pandas as pd
import pytest

import dtale.pandas_util as pandas_util
from dtale.charts.utils import build_base_chart

if pandas_util.is_pandas2():
    AGGS = "sum mean count nunique first last median min max std var prod"
else:
    AGGS = "sum mean count nunique first last median min max std var prod mad"
AGGS = AGGS.split() + ["pctsum", "pctct", "drop_duplicates"]


def source_data():
    rng = np.random.RandomState(0)
    df = pd.DataFrame(
        dict(
            date=pd.to_datetime("20260101")
            + pd.to_timedelta(rng.randint(0, 4, 50), "D"),
            group=rng.choice(["a", "b", "c"], 50),
            frame=rng.choice([1, 2], 50),
            val=rng.randint(1, 100, 50) / 4.0,
            val2=rng.randint(0, 5, 50),
        )
    )
    df.loc[:, "missing"] = df["group"].where(df["group"] != "c", np.nan)
    return df


def chart_data(output):
    data = [
        pd.DataFrame({k: v for k, v in series.items() if k != "_filter_"})
        for frame in output.get("frames") or [output]
        for series in frame["data"].values()
    ]
    return pd.concat(data)


def assert_same_code_data(output, code):
    scope = dict(df=source_data(), pd=pd)
    exec("\n".join(code), scope)
    code_data = scope["chart_data"]
    output = chart_data(output)
    cols = [c for c in output.columns if "||" in c]
    assert len(output) == len(code_data) > 0
    assert set(cols) == {c for c in code_data.columns if "||" in c}
    sort_cols = [c for c in output.columns if c in ["missing", "group", "frame"]]
    sort_cols += ["x"] + cols
    code_data = code_data[sort_cols].sort_values(sort_cols)
    output = output[sort_cols].sort_values(sort_cols)
    for col in cols:
        np.testing.assert_allclose(
            code_data[col].astype("float"), output[col].astype("float"), atol=1e-6
        )
    return output


@pytest.mark.unit
@pytest.mark.parametrize("agg", AGGS)
@pytest.mark.parametrize("y", [["val"], ["val", "val2"]], ids=["one_y", "two_y"])
@pytest.mark.parametrize("group", [None, "group", "missing"])
def test_aggregation(agg, y, group):
    kwargs = dict(group_col=[group]) if group else {}
    output, code = build_base_chart(
        source_data(), "date", y, agg=agg, allow_duplicates=True, **kwargs
    )
    output = assert_same_code_data(output, code)
    assert all("{}||{}".format(col, agg) in output for col in y)


@pytest.mark.unit
@pytest.mark.parametrize("agg", [agg for agg in AGGS if agg != "drop_duplicates"])
@pytest.mark.parametrize("group", [None, "group"])
def test_animation(agg, group):
    kwargs = dict(group_col=[group]) if group else {}
    output, code = build_base_chart(
        source_data(), "date", ["val"], agg=agg, animate_by="frame", **kwargs
    )
    assert_same_code_data(output, code)


@pytest.mark.unit
def test_extended_aggregation():
    aggs = [("val", "first"), ("val", "pctsum"), ("val2", "pctct"), ("val2", "last")]
    output, code = build_base_chart(
        source_data(),
        "date",
        ["val", "val2"],
        group_col=["group"],
        extended_aggregation=[dict(col=col, agg=agg) for col, agg in aggs],
    )
    assert_same_code_data(output, code)


@pytest.mark.unit
def test_percentage_count_of_two_columns():
    output, _ = build_base_chart(
        source_data(), "date", ["val", "val2"], agg="pctct", group_col=["group"]
    )
    output = chart_data(output)
    assert list(output["val||pctct"]) == list(output["val2||pctct"])
    np.testing.assert_allclose(output.groupby("x")["val||pctct"].sum(), 100, atol=1e-4)
