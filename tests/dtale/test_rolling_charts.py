import numpy as np
import pandas as pd
import pytest

import dtale.pandas_util as pandas_util
from dtale.charts.utils import ChartBuildingError, build_base_chart
from dtale.dash_application.charts import build_chart
from tests.dtale import build_data_inst


def source_data():
    df = pd.DataFrame(
        dict(
            # not sorted by date
            date=pd.date_range("20260101", periods=6)[::-1].repeat(2),
            group=["a", "b"] * 6,
            num=range(12),
            val=[3.0, 1.0, 4.0, 1.0, 5.0, 9.0, 2.0, 6.0, 5.0, 3.0, 5.0, 8.0],
            val2=[2.0, 7.0, 1.0, 8.0, 2.0, 8.0, 1.0, 8.0, 2.0, 8.0, 4.0, 5.0],
        )
    )
    df.loc[:, "missing"] = df["group"].where(df["group"] == "a", np.nan)
    return df


def run_code(code):
    scope = dict(df=source_data(), pd=pd)
    exec("\n".join(code), scope)
    return scope["chart_data"]


def expected_rolling(data, col, window, comp):
    vals = getattr(data.sort_values("date")[col].rolling(window), comp)()
    return list(vals.dropna().round(6))


ROLLING = dict(agg="rolling", rolling_win=3, rolling_comp="mean")


def extended(*args):
    keys = ["col", "agg", "window", "rolling_comp"]
    return dict(extended_aggregation=[dict(zip(keys, vals)) for vals in args])


@pytest.mark.unit
@pytest.mark.parametrize(
    "kwargs", [ROLLING, extended(("val", "rolling", 3, "mean"))], ids=["agg", "ext"]
)
@pytest.mark.parametrize("group", ["group", "missing"])
def test_rolling_by_group(kwargs, group):
    df = source_data()
    data, code = build_base_chart(df, "date", ["val"], group_col=[group], **kwargs)
    output = run_code(code)
    groups = ["a", "b"] if group == "group" else ["a"]
    assert len(data["data"]) == len(groups)
    for g in groups:
        expected = expected_rolling(df[df[group] == g], "val", 3, "mean")
        assert len(expected) == 4
        series = data["data"]["({}: {})".format(group, g)]
        assert series["val||rolling"] == expected
        assert series["x"][0] == "2026-01-03"
        code_data = output[output[group] == g]["val||rolling"]
        assert list(code_data.round(6)) == expected


@pytest.mark.skipif(not pandas_util.has_dropna(), reason="requires groupby dropna")
def test_rolling_keeps_missing_group():
    df = source_data()
    data, code = build_base_chart(
        df, "date", ["val"], group_col=["missing"], dropna=False, **ROLLING
    )
    output = run_code(code)
    assert sorted(data["data"]) == ["(missing: NaN)", "(missing: a)"]
    for name, is_missing in [("NaN", True), ("a", False)]:
        expected = expected_rolling(
            df[df["missing"].isnull() == is_missing], "val", 3, "mean"
        )
        # the rows without a full window are also kept
        vals = data["data"]["(missing: {})".format(name)]["val||rolling"]
        assert vals == [None, None] + expected
        code_data = output[output["missing"].isnull() == is_missing]["val||rolling"]
        assert list(code_data.dropna().round(6)) == expected


@pytest.mark.unit
def test_rolling_without_group():
    df = source_data()
    data, code = build_base_chart(df, "num", ["val", "val2"], **ROLLING)
    output = run_code(code)
    for col in ["val", "val2"]:
        expected = list(df[col].rolling(3).mean().dropna().round(6))
        assert data["data"]["all"][col + "||rolling"] == expected
        assert list(output[col + "||rolling"].round(6)) == expected


@pytest.mark.unit
def test_rolling_with_other_aggregations():
    df = source_data()
    kwargs = extended(
        ("val", "rolling", 3, "max"),
        ("val2", "rolling", 2, "sum"),
        ("val", "mean", None, None),
    )
    data, code = build_base_chart(df, "num", ["val", "val2"], **kwargs)
    output = run_code(code)
    expected = {
        "val||rolling": df["val"].rolling(3).max(),
        "val2||rolling": df["val2"].rolling(2).sum(),
        "val||mean": df["val"],
    }
    for col, vals in expected.items():
        assert data["data"]["all"][col] == list(vals[2:])
        assert list(output[col]) == list(vals[2:])

    # there are two rows for each date
    with pytest.raises(ChartBuildingError):
        build_base_chart(df, "date", ["val", "val2"], **kwargs)


@pytest.mark.unit
@pytest.mark.parametrize("chart_type", ["line", "bar"])
@pytest.mark.parametrize("group", [None, ["group"]])
@pytest.mark.parametrize("use_extended", [False, True])
def test_rolling_chart(chart_type, group, use_extended):
    build_data_inst({1: source_data()})
    inputs = dict(agg="rolling", window=3, rolling_comp="mean")
    if use_extended:
        inputs = dict(agg="raw", **extended(("val", "rolling", 3, "mean")))
    chart = build_chart(
        data_id=1,
        chart_type=chart_type,
        x="date" if group else "num",
        y=["val"],
        group=group,
        barmode="group",
        cpg=False,
        cpy=False,
        yaxis={},
        **inputs
    )[0]
    traces = chart.children[1].figure["data"]
    assert len(traces) == (2 if group else 1)
    assert all(len(trace["y"]) == (4 if group else 10) for trace in traces)
