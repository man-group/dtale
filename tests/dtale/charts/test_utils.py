import mock
import numpy as np
import pandas as pd
import pytest

import dtale.charts.utils as chart_utils
from dtale.pandas_util import is_pandas3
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
