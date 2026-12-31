# coding=utf-8
"""pandas 2 removed the function behind the aggregation "Mean Absolute Deviation"."""

import numpy as np
import pandas as pd
import pytest

import dtale.global_state as global_state
from dtale.app import build_app
from dtale.charts.utils import build_base_chart
from dtale.column_analysis import CategoryAnalysis
from dtale.column_builders import ExpandingBuilder, TransformColumnBuilder
from dtale.column_replacements import ValueReplacement
from dtale.data_reshapers import AggregateBuilder, PivotBuilder, ResampleBuilder
from dtale.timeseries_analysis import build_data
from dtale.views import build_dtypes_state
from tests.dtale import build_data_inst

# deviations of [1, 2, 6]: 2, 1, 3 and of [1, 3]: 1, 1
DEVIATIONS = {"a": 2.0, "b": 1.0}


@pytest.fixture
def df():
    return pd.DataFrame(
        dict(
            date=pd.to_datetime(["2026-01-01"] * 3 + ["2026-01-02"] * 3),
            group=["a", "a", "a", "b", "b", "b"],
            kind=["x"] * 6,
            val=[1.0, 2.0, 6.0, 1.0, np.nan, 3.0],
        )
    )


def run_code(code, df, name="df"):
    scope = dict(df=df.copy(), pd=pd, np=np)
    exec(code if isinstance(code, str) else "\n".join(code), scope)
    return scope[name]


@pytest.mark.unit
@pytest.mark.parametrize("extended", [True, False])
def test_chart(df, extended):
    kwargs = dict(agg="mad")
    if extended:
        kwargs = dict(extended_aggregation=[dict(col="val", agg="mad")])
    output, code = build_base_chart(df, "date", "val", **kwargs)
    assert output["data"]["all"]["val||mad"] == [2, 1]
    assert run_code(code, df, "chart_data")["val||mad"].tolist() == [2, 1]


@pytest.mark.unit
def test_pivot(df):
    cfg = dict(index=["group"], columns=["kind"], values=["val"], aggfunc="mad")
    builder = PivotBuilder(cfg)
    output = builder.reshape(df)
    assert output["x"].to_dict() == DEVIATIONS
    pd.testing.assert_frame_equal(run_code(builder.build_code(), df), output)


@pytest.mark.unit
@pytest.mark.parametrize("cols", [["val"], None])
def test_aggregate(df, cols):
    cfg = dict(index=["group"], agg=dict(type="func", func="mad", cols=cols))
    builder = AggregateBuilder(cfg)
    df = df[["group", "val"]]
    output = builder.reshape(df)
    assert output["val"].to_dict() == DEVIATIONS
    pd.testing.assert_frame_equal(run_code(builder.build_code(), df), output)


@pytest.mark.unit
def test_aggregate_column_with_same_name(df):
    df = df[["group", "val"]].rename(columns=dict(val="mad"))
    cfg = dict(index=["group"], agg=dict(type="func", func="mad"))
    assert AggregateBuilder(cfg).reshape(df)["mad"].to_dict() == DEVIATIONS


@pytest.mark.unit
def test_aggregate_by_column(df):
    agg = dict(type="col", cols=dict(val=["mean", "mad"]))
    builder = AggregateBuilder(dict(index=["group"], agg=agg))
    output = builder.reshape(df)
    assert list(output.columns) == ["val mean", "val mad"]
    assert output["val mad"].to_dict() == DEVIATIONS
    pd.testing.assert_frame_equal(run_code(builder.build_code(), df), output)


@pytest.mark.unit
def test_aggregate_without_index(df):
    df = df[df["group"] == "a"]
    builder = AggregateBuilder(dict(agg=dict(type="func", func="mad", cols=["val"])))
    output = builder.reshape(df)
    assert output["val"].tolist() == [2]
    pd.testing.assert_frame_equal(run_code(builder.build_code(), df), output)

    agg = dict(type="col", cols=dict(val=["mean", "mad"]))
    builder = AggregateBuilder(dict(agg=agg))
    output = builder.reshape(df)
    assert output["val"].to_dict() == dict(mean=3, mad=2)
    pd.testing.assert_frame_equal(run_code(builder.build_code(), df), output)


@pytest.mark.unit
def test_resample(df):
    cfg = dict(index="date", columns=["val"], freq="D", agg="mad")
    builder = ResampleBuilder(cfg)
    output = builder.reshape(df)
    assert output["val"].tolist() == [2, 1]
    pd.testing.assert_frame_equal(run_code(builder.build_code(), df), output)


@pytest.mark.unit
def test_transform(df):
    builder = TransformColumnBuilder("dev", dict(group=["group"], col="val", agg="mad"))
    output = builder.build_column(df)
    assert output.tolist() == [2, 2, 2, 1, 1, 1]
    pd.testing.assert_series_equal(run_code(builder.build_code(), df)["dev"], output)


@pytest.mark.unit
def test_replacement(df):
    cfg = [dict(value="nan", type="agg", replace="mad")]
    builder = ValueReplacement("val", cfg, "new")
    output = builder.build_column(df)
    # deviations from the mean of 2.6: 1.6, 0.6, 3.4, 1.6 and 0.4
    assert output[4] == pytest.approx(1.52)
    code_output = run_code(builder.build_code(df), df)["new"]
    assert code_output.tolist() == pytest.approx(output.tolist())


@pytest.mark.unit
def test_timeseries(df):
    assert build_data(df, dict(index="date", col="val", agg="mad")).tolist() == [2, 1]


@pytest.mark.unit
def test_category_analysis(df):
    class Parent(object):
        data = df
        selected_col = "val"

    class Request(object):
        args = dict(categoryCol="group", categoryAgg="mad")

    output, code = CategoryAnalysis(Request()).build(Parent())
    assert dict(zip(output["labels"], output["data"])) == DEVIATIONS
    code = code[: code.index("charts = [")]
    chart = run_code(code, df, "chart")
    assert dict(zip(chart["labels"], chart["data"])) == DEVIATIONS


@pytest.mark.unit
@pytest.mark.parametrize(
    "agg,expected",
    [("mad", [0, 0.5, 2, 2]), ("prod", [1, 2, 12, 12]), ("sum", [1, 3, 9, 9])],
)
def test_expanding(agg, expected):
    df = pd.DataFrame(dict(val=[1.0, 2.0, 6.0, np.nan]))
    builder = ExpandingBuilder("new", dict(col="val", periods=1, agg=agg))
    output = builder.build_column(df)
    assert output.round(6).tolist() == expected
    code_output = run_code(builder.build_code(), df)["new"]
    pd.testing.assert_series_equal(code_output, output)


@pytest.mark.unit
@pytest.mark.parametrize("analysis_type", ["value_counts", "word_value_counts"])
@pytest.mark.parametrize("agg", ["mad", "sum", "pctsum"])
def test_value_counts_ordinal(analysis_type, agg):
    data = pd.DataFrame(dict(key=["a", "a", "a", "b"], val=[1, 2, 6, 3]))
    build_data_inst({"1": data})
    global_state.set_dtypes("1", build_dtypes_state(data))
    global_state.set_settings("1", {})
    with build_app(url="http://localhost:40000").test_client() as c:
        response = c.get(
            "/dtale/column-analysis/1",
            query_string=dict(
                col="key",
                type=analysis_type,
                top=5,
                ordinalCol="val",
                ordinalAgg=agg,
            ),
        ).get_json()
    assert "error" not in response, response.get("error")
    exec(response["code"], dict(df=data.copy(), pd=pd, np=np))
    if agg == "mad":
        ordinal = dict(zip(response["labels"], response["ordinal"]))
        assert ordinal == dict(a=2, b=0)


@pytest.mark.unit
def test_exported_code_with_a_column_named_mad(df):
    # older versions of pandas treat "mad" as the column rather than the method
    df = df[["group", "val"]].rename(columns=dict(val="mad"))
    builder = AggregateBuilder(dict(index=["group"], agg=dict(type="func", func="mad")))
    output = builder.reshape(df)
    pd.testing.assert_frame_equal(run_code(builder.build_code(), df), output)
