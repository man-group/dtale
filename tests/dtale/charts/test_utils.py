import mock
import numpy as np
import pandas as pd
import pytest

import dtale.charts.utils as chart_utils
from dtale.pandas_util import check_pandas_version, is_pandas3
from tests import ExitStack
from tests.dtale.test_charts import build_col_def


@pytest.mark.unit
def test_set_mapbox_token():
    with ExitStack() as stack:
        stack.enter_context(mock.patch("dtale.charts.utils.MAPBOX_TOKEN", None))

        chart_utils.set_mapbox_token("test")
        assert chart_utils.MAPBOX_TOKEN == "test"


@pytest.mark.unit
def test_valid_chart_w_invalid_map_chart():
    assert not chart_utils.valid_chart(
        "maps", map_type="choropleth", loc_mode="geojson-id", geojson=None
    )


@pytest.mark.unit
def test_valid_chart_w_invalid_candlestick_chart():
    assert not chart_utils.valid_chart("candlestick", cs_x=None)
    assert chart_utils.valid_chart(
        "candlestick",
        cs_x="x",
        cs_open="open",
        cs_close="close",
        cs_high="high",
        cs_low="low",
    )


@pytest.mark.unit
def test_valid_chart_w_invalid_treemap_chart():
    assert not chart_utils.valid_chart("treemap", treemap_value=None)
    assert not chart_utils.valid_chart("treemap", treemap_value="a", treemap_label=None)
    assert chart_utils.valid_chart("treemap", treemap_value="x", treemap_label="open")


@pytest.mark.unit
def test_convert_date_val_to_date():
    assert (
        chart_utils.convert_date_val_to_date("2020-01-01").strftime("%Y%m%d")
        == "20200101"
    )
    assert (
        chart_utils.convert_date_val_to_date(1577854800000).strftime("%Y%m%d")
        == "20200101"
    )


@pytest.mark.unit
def test_group_filter_handler():
    expected = "`date` == '20200101'"
    if is_pandas3():
        expected = "`date` > '20191231' and `date` < '20200102'"
    assert chart_utils.group_filter_handler("date", "2020-01-01", "D")[0] == expected
    assert chart_utils.group_filter_handler("date", 1577854800000, "D")[0] == expected


@pytest.mark.unit
def test_build_agg_data(unittest, rolling_data):
    import dtale.views as views

    df, _ = views.format_data(rolling_data)
    extended_aggregation = [
        dict(col="0", agg="mean"),
        dict(col="0", agg="sum"),
        dict(col="1", agg="mean"),
    ]
    output, code, cols = chart_utils.build_agg_data(
        df, "date", ["0", "1"], {}, None, extended_aggregation=extended_aggregation
    )
    unittest.assertEqual(
        sorted(output.columns),
        [
            build_col_def("mean", "0"),
            build_col_def("sum", "0"),
            build_col_def("mean", "1"),
            "date",
        ],
    )
    unittest.assertEqual(
        sorted(cols),
        [
            build_col_def("mean", "0"),
            build_col_def("sum", "0"),
            build_col_def("mean", "1"),
        ],
    )

    output, code, cols = chart_utils.build_agg_data(df, "date", ["0", "1"], {}, "mean")
    unittest.assertEqual(
        list(output.columns),
        ["date", build_col_def("mean", "0"), build_col_def("mean", "1")],
    )
    unittest.assertEqual(cols, [build_col_def("mean", "0"), build_col_def("mean", "1")])

    output, code, cols = chart_utils.build_agg_data(
        df, "date", ["0", "1"], {}, "drop_duplicates"
    )
    unittest.assertEqual(
        list(output.columns),
        [
            "index",
            "date",
            build_col_def("drop_duplicates", "0"),
            build_col_def("drop_duplicates", "1"),
        ],
    )
    unittest.assertEqual(
        cols,
        [build_col_def("drop_duplicates", "0"), build_col_def("drop_duplicates", "1")],
    )

    extended_aggregation = [
        dict(col="0", agg="mean"),
        dict(col="0", agg="pctsum"),
        dict(col="1", agg="mean"),
        dict(col="1", agg="first"),
    ]
    output, code, cols = chart_utils.build_agg_data(
        df, "date", ["0", "1"], {}, None, extended_aggregation=extended_aggregation
    )
    unittest.assertEqual(
        sorted(list(output.columns)),
        [
            build_col_def("mean", "0"),
            build_col_def("pctsum", "0"),
            build_col_def("first", "1"),
            build_col_def("mean", "1"),
            "date",
        ],
    )
    unittest.assertEqual(
        sorted(cols),
        [
            build_col_def("mean", "0"),
            build_col_def("pctsum", "0"),
            build_col_def("first", "1"),
            build_col_def("mean", "1"),
        ],
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "bin_type,expected",
    [
        ("width", [9, 1]),  # up to 50 and up to 100
        ("freq", [5, 5]),
    ],
)
def test_build_base_chart_bins(bin_type, expected):
    # the missing value has no bin, all other values (also the smallest one) have one
    group = [0, 1, 2, 3, 4, 5, 6, 7, 8, 100, np.nan]
    df = pd.DataFrame(dict(x=range(11), y=1.0, g=group))

    output, code = chart_utils.build_base_chart(
        df,
        "x",
        ["y"],
        group_col=["g"],
        group_type="bins",
        bins_val=2,
        bin_type=bin_type,
    )
    counts = {k: len(v["x"]) for k, v in output["data"].items() if "nan" not in k}
    assert sorted(counts.values(), reverse=True) == expected
    largest = [k for k, v in output["data"].items() if 9 in v["x"]]
    assert largest[0].endswith("100.0])")

    # the exported code creates the same groups
    scope = dict(df=df, pd=pd, np=np)
    exec("\n".join(code), scope)
    exported = scope["chart_data"]["g"].value_counts().to_dict()
    exported = {"(g: {})".format(k): v for k, v in exported.items() if k != "nan"}
    assert exported == counts


@pytest.mark.unit
@pytest.mark.parametrize("bin_type", ["width", "freq"])
def test_build_base_chart_bins_all_missing(bin_type):
    df = pd.DataFrame(dict(x=range(3), y=1.0, g=np.nan))
    with pytest.raises(Exception) as error:
        chart_utils.build_base_chart(
            df, "x", ["y"], group_col=["g"], bins_val=2, bin_type=bin_type
        )
    assert 'All data for column "g" is NaN!' in str(error.value)


@pytest.mark.unit
@pytest.mark.skipif(
    not check_pandas_version("1.1.0"),
    reason="missing groups need pandas 1.1",
)
@pytest.mark.parametrize(
    "freq,expected",
    [
        ("H", {"date.dt.date: 20261230, date.dt.hour: 22": [0, 1]}),
        ("H2", {"date.dt.hour: 22": [0, 1, 3]}),
        ("WD", {"date.dt.dayofweek: 2": [0, 1]}),
        ("D", {"date.dt.date: 20261230": [0, 1]}),
        # the last week of 2026 ends in 2027
        ("W", {"date.dt.year: 2026, date.dt.week: 53": [0, 1, 2, 3]}),
        ("M", {"date.dt.year: 2026, date.dt.month: 12": [0, 1]}),
        ("Q", {"date.dt.year: 2027, date.dt.quarter: 1": [2, 3]}),
        ("Y", {"date.dt.year: 2027": [2, 3]}),
    ],
)
@pytest.mark.parametrize("missing", [False, True])
def test_build_base_chart_date_freq_groups(freq, expected, missing):
    dates = ["2026-12-30 22:10", "2026-12-30 22:50", "2027-01-01 05:00"]
    dates = list(pd.to_datetime(dates + ["2027-01-03 22:00"]))
    if missing:
        dates.append(pd.NaT)
    df = pd.DataFrame(dict(date=dates, x=range(len(dates)), y=1.0))
    group_col = build_col_def(freq, "date")

    options = chart_utils.find_group_vals(df, [group_col])
    output = {}
    for option in options:
        chart, _ = chart_utils.build_base_chart(
            df,
            "x",
            "y",
            group_col=[group_col],
            group_type="groups",
            group_val=[{group_col: option[group_col]}],
            dropna=False,
        )
        ((label, group),) = chart["data"].items()
        output[label[1:-1]] = group["x"]
        chart_data, _ = chart_utils.retrieve_chart_data(df, "x", group_col)
        assert list(chart_data.query(group["_filter_"])["x"]) == group["x"]
    assert sorted(x for vals in output.values() for x in vals) == list(df["x"])
    for label, x in expected.items():
        assert output[label] == x
    assert ("date: NaN" in output) == missing

    # all groups at once, which is what the chart builder selects by default
    chart, _ = chart_utils.build_base_chart(
        df,
        "x",
        "y",
        group_col=[group_col],
        group_type="groups",
        group_val=[{group_col: option[group_col]} for option in options],
        dropna=False,
    )
    assert len(chart["data"]) == len(options)


@pytest.mark.unit
def test_build_group_inputs_filter_date_freq():
    group_col = build_col_def("M", "date")
    df = pd.DataFrame(dict(date=pd.date_range("20270101", periods=3)))
    _, label = chart_utils.build_group_inputs_filter(df, [{group_col: "2027-01-31"}])
    assert label == "date.dt.year: 2027, date.dt.month: 1"
