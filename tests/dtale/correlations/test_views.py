import numpy as np
import pandas as pd
import json
import platform
import pytest

import dtale.global_state as global_state
import dtale.pandas_util as pandas_util

from dtale.charts.utils import CHART_POINTS_LIMIT
from dtale.utils import parse_version

from tests.dtale.test_views import app, build_ts_data
from tests.dtale import build_data_inst, build_settings, build_dtypes

CORRELATIONS_CODE = """# DISCLAIMER: 'df' refers to the data you passed in when calling 'dtale.show'

import numpy as np
import pandas as pd

if isinstance(df, (pd.DatetimeIndex, pd.MultiIndex)):
\tdf = df.to_frame(index=False)

# remove any pre-existing indices for ease of use in the D-Tale code, but this is not required
if isinstance(df, pd.Series):
\tdf = df.to_frame()
if not df.index.equals(pd.RangeIndex(0, len(df))):
\tdf = df.reset_index()
elif df.index.name:
\tdf = df.reset_index().drop('index', axis=1, errors='ignore')
elif list(df.columns).count('index') == 1 and df['index'].tolist() == list(range(len(df))):
\tdf = df.drop('index', axis=1)
df.columns = [str(c) for c in df.columns]  # update columns to strings in case they are numbers

corr_cols = [
\t'security_id', 'foo', 'bar'
]
corr_data = df[corr_cols]
corr_data = np.corrcoef(corr_data.values, rowvar=False)
corr_data = pd.DataFrame(corr_data, columns=corr_cols, index=corr_cols)
corr_data.index.name = str('column')
corr_data = corr_data.reset_index()"""


@pytest.mark.unit
def test_correlation_analysis(unittest, rolling_data):
    import dtale.views as views

    with app.test_client() as c:
        df, _ = views.format_data(rolling_data)
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        response = c.get("/dtale/corr-analysis/{}".format(c.port))
        response_data = response.get_json()
        ranks = response_data["ranks"]
        corrs = response_data["corrs"]
        assert len(ranks) == 5
        assert all(r["column"] in corrs for r in ranks)
        assert all(r["missing"] == 0 for r in ranks)


@pytest.mark.unit
def test_correlation_analysis_missing_values():
    import dtale.views as views

    df = pd.DataFrame(
        dict(
            a=[1.0, 2.0, 3.0, 4.0, np.nan],
            b=[2.0, 4.0, 6.0, 8.0, 0.0],
            c=["v", "w", "x", "y", "z"],
        )
    )
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        response = c.get("/dtale/corr-analysis/{}".format(c.port)).get_json()
        assert response["column_name"] == "a"
        assert response["max_score"] == pytest.approx(1.0)
        ranks = {r["column"]: r["missing"] for r in response["ranks"]}
        assert ranks == {"a": 1, "b": 0}


@pytest.mark.unit
def test_get_correlations(unittest, test_data, rolling_data):
    import dtale.views as views

    with app.test_client() as c:
        test_data, _ = views.format_data(test_data)
        build_data_inst({c.port: test_data})
        build_dtypes({c.port: views.build_dtypes_state(test_data)})
        response = c.get("/dtale/correlations/{}".format(c.port))
        response_data = response.get_json()
        expected = dict(
            data=[
                dict(column="security_id", security_id=1.0, foo=None, bar=None),
                dict(column="foo", security_id=None, foo=None, bar=None),
                dict(column="bar", security_id=None, foo=None, bar=None),
            ],
            dates=[],
            pps=None,
            dummyColMappings={},
            strings=["baz"],
        )
        unittest.assertEqual(
            {k: v for k, v in response_data.items() if k != "code"},
            expected,
            "should return correlations",
        )
        unittest.assertEqual(response_data["code"], CORRELATIONS_CODE)

        response = c.get(
            "/dtale/correlations/{}".format(c.port),
            query_string={"encodeStrings": True},
        )
        response_data = response.get_json()
        unittest.assertEqual(response_data["dummyColMappings"], {"baz": ["baz_baz"]})

    with app.test_client() as c:
        build_data_inst({c.port: test_data})
        build_dtypes({c.port: views.build_dtypes_state(test_data)})
        global_state.set_app_settings(dict(enable_custom_filters=True))
        settings = {c.port: {"query": "missing_col == 'blah'"}}
        build_settings(settings)
        response = c.get("/dtale/correlations/{}".format(c.port))
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["error"],
            "name 'missing_col' is not defined",
            "should handle correlations exception",
        )

    with app.test_client() as c:
        test_data.loc[test_data.security_id == 1, "bar"] = np.nan
        test_data2 = test_data.copy()
        test_data2.loc[:, "date"] = pd.Timestamp("20000102")
        test_data = pd.concat([test_data, test_data2], ignore_index=True)
        build_data_inst({c.port: test_data})
        build_dtypes({c.port: views.build_dtypes_state(test_data)})
        response = c.get("/dtale/correlations/{}".format(c.port))
        response_data = response.get_json()
        expected = dict(
            data=[
                dict(column="security_id", security_id=1.0, foo=None, bar=None),
                dict(column="foo", security_id=None, foo=None, bar=None),
                dict(column="bar", security_id=None, foo=None, bar=None),
            ],
            dates=[dict(name="date", rolling=False)],
            pps=None,
            dummyColMappings={},
            strings=["baz"],
        )
        unittest.assertEqual(
            {k: v for k, v in response_data.items() if k != "code"},
            expected,
            "should return correlations",
        )

    df, _ = views.format_data(rolling_data)
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        response = c.get("/dtale/correlations/{}".format(c.port))
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["dates"],
            [dict(name="date", rolling=True)],
            "should return correlation date columns",
        )

    if parse_version(platform.python_version()) < parse_version("3.10.0"):
        with app.test_client() as c:
            build_data_inst({c.port: df})
            build_dtypes({c.port: views.build_dtypes_state(df)})
            response = c.get(
                "/dtale/correlations/{}".format(c.port), query_string=dict(image=True)
            )
            assert response.content_type == "image/png"


@pytest.mark.skipif(
    parse_version(platform.python_version()) < parse_version("3.6.0")
    or not pandas_util.check_pandas_version("1.0.0"),
    reason="requires python 3.6 or higher and pandas 1.0.0 or higher",
)
def test_get_pps_matrix(unittest, test_data):
    import dtale.views as views

    with app.test_client() as c:
        test_data, _ = views.format_data(test_data)
        build_data_inst({c.port: test_data})
        build_dtypes({c.port: views.build_dtypes_state(test_data)})
        response = c.get(
            "/dtale/correlations/{}".format(c.port), query_string=dict(pps=True)
        )
        response_data = response.json
        expected = [
            {"bar": 1, "column": "bar", "foo": 0, "security_id": 0},
            {"bar": 0, "column": "foo", "foo": 1, "security_id": 0},
            {"bar": 0, "column": "security_id", "foo": 0, "security_id": 1},
        ]
        unittest.assertEqual(response_data["data"], expected, "should return scores")
        pps_val = next(
            (
                p
                for p in response_data["pps"]
                if p["y"] == "security_id" and p["x"] == "foo"
            ),
            None,
        )
        expected = {
            "baseline_score": 12.5,
            "case": "regression",
            "is_valid_score": "True",
            "metric": "mean absolute error",
            "model": "DecisionTreeRegressor()",
            "model_score": 12.635071,
            "ppscore": 0,
            "x": "foo",
            "y": "security_id",
        }
        unittest.assertEqual(pps_val, expected, "should return PPS information")
        assert "import ppscore" in response_data["code"]
        assert "corr_data = ppscore.matrix(corr_data)" in response_data["code"]


CORRELATIONS_TS_CODE = """# DISCLAIMER: 'df' refers to the data you passed in when calling 'dtale.show'

import pandas as pd

if isinstance(df, (pd.DatetimeIndex, pd.MultiIndex)):
\tdf = df.to_frame(index=False)

# remove any pre-existing indices for ease of use in the D-Tale code, but this is not required
if isinstance(df, pd.Series):
\tdf = df.to_frame()
if not df.index.equals(pd.RangeIndex(0, len(df))):
\tdf = df.reset_index()
elif df.index.name:
\tdf = df.reset_index().drop('index', axis=1, errors='ignore')
elif list(df.columns).count('index') == 1 and df['index'].tolist() == list(range(len(df))):
\tdf = df.drop('index', axis=1)
df.columns = [str(c) for c in df.columns]  # update columns to strings in case they are numbers

corr_ts = df.groupby('date')[['foo', 'bar']].corr(method='pearson')
corr_ts.index.names = ['date', 'column']
corr_ts = corr_ts.reset_index()
corr_ts = corr_ts[corr_ts.column == 'foo'][['date', 'bar']]

corr_ts.columns = ['date', 'corr']"""


@pytest.mark.skipif(
    not pandas_util.check_pandas_version("1.0.0"),
    reason="requires pandas 1.0.0 or higher",
)
def test_get_correlations_ts(unittest, rolling_data):
    import dtale.views as views

    test_data = pd.DataFrame(
        build_ts_data(size=50), columns=["date", "security_id", "foo", "bar"]
    )
    test_data.loc[:, "baz"] = "baz"

    no_pps = parse_version(platform.python_version()) < parse_version("3.6.0")

    with app.test_client() as c:
        build_data_inst({c.port: test_data})
        params = dict(dateCol="date", cols=json.dumps(["foo", "bar"]))
        response = c.get(
            "/dtale/correlations-ts/{}".format(c.port), query_string=params
        )
        response_data = response.get_json()
        expected = {
            "data": {
                "all": {
                    "x": [
                        "2000-01-01",
                        "2000-01-02",
                        "2000-01-03",
                        "2000-01-04",
                        "2000-01-05",
                    ],
                    "corr": [1.0, 1.0, 1.0, 1.0, 1.0],
                }
            },
            "max": {"corr": 1.0, "x": "2000-01-05"},
            "min": {"corr": 1.0, "x": "2000-01-01"},
            "pps": (
                None
                if no_pps
                else {
                    "baseline_score": 12.5,
                    "case": "regression",
                    "is_valid_score": True,
                    "metric": "mean absolute error",
                    "model": "DecisionTreeRegressor()",
                    "model_score": 0.0,
                    "ppscore": 1.0,
                    "x": "foo",
                    "y": "bar",
                }
            ),
            "success": True,
        }
        unittest.assertEqual(
            {k: v for k, v in response_data.items() if k != "code"},
            expected,
            "should return timeseries correlation",
        )
        unittest.assertEqual(response_data["code"], CORRELATIONS_TS_CODE)

        params["cols"] = json.dumps(["foo", "baz_baz"])
        params["dummyCols"] = json.dumps(["baz"])
        response = c.get(
            "/dtale/correlations-ts/{}".format(c.port), query_string=params
        )
        response_data = response.get_json()
        assert response_data["success"]

        params["cols"] = json.dumps(["foo", "bar"])
        del params["dummyCols"]
        params["rolling"] = False
        params["rollingWindow"] = 4
        params["minPeriods"] = 4
        response = c.get(
            "/dtale/correlations-ts/{}".format(c.port), query_string=params
        )
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["data"]["all"]["x"], ["2000-01-04", "2000-01-05"]
        )

    df, _ = views.format_data(rolling_data)
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        params = dict(
            dateCol="date", cols=json.dumps(["0", "1"]), rolling=True, rollingWindow="4"
        )
        response = c.get(
            "/dtale/correlations-ts/{}".format(c.port), query_string=params
        )
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["success"], True, "should return rolling correlation"
        )

    # Test rolling correlation with min_periods (covers views.py line 3533)
    df, _ = views.format_data(rolling_data)
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        params = dict(
            dateCol="date",
            cols=json.dumps(["0", "1"]),
            rolling=True,
            rollingWindow="4",
            minPeriods="2",
        )
        response = c.get(
            "/dtale/correlations-ts/{}".format(c.port), query_string=params
        )
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["success"],
            True,
            "should return rolling correlation with min_periods",
        )

    with app.test_client() as c:
        build_data_inst({c.port: test_data})
        global_state.set_app_settings(dict(enable_custom_filters=True))
        settings = {c.port: {"query": "missing_col == 'blah'"}}
        build_settings(settings)
        response = c.get("/dtale/correlations-ts/{}".format(c.port))
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["error"],
            "name 'missing_col' is not defined",
            "should handle correlations exception",
        )


SCATTER_CODE = """# DISCLAIMER: 'df' refers to the data you passed in when calling 'dtale.show'

import pandas as pd

if isinstance(df, (pd.DatetimeIndex, pd.MultiIndex)):
\tdf = df.to_frame(index=False)

# remove any pre-existing indices for ease of use in the D-Tale code, but this is not required
if isinstance(df, pd.Series):
\tdf = df.to_frame()
if not df.index.equals(pd.RangeIndex(0, len(df))):
\tdf = df.reset_index()
elif df.index.name:
\tdf = df.reset_index().drop('index', axis=1, errors='ignore')
elif list(df.columns).count('index') == 1 and df['index'].tolist() == list(range(len(df))):
\tdf = df.drop('index', axis=1)
df.columns = [str(c) for c in df.columns]  # update columns to strings in case they are numbers

scatter_data = df[df['date'] == '2000-01-01']
scatter_data = scatter_data[['foo', 'bar']].dropna(how='any')
scatter_data['_corr_index'] = scatter_data.index
s0 = scatter_data['foo']
s1 = scatter_data['bar']
pearson = s0.corr(s1, method='pearson')
spearman = s0.corr(s1, method='spearman')

import ppscore

pps = ppscore.score(scatter_data, 'foo', 'bar')
only_in_s0 = len(scatter_data[scatter_data['foo'].isnull()])
only_in_s1 = len(scatter_data[scatter_data['bar'].isnull()])"""


@pytest.mark.skipif(
    not pandas_util.check_pandas_version("1.0.0"),
    reason="requires pandas 1.0.0 or higher",
)
def test_get_scatter(unittest, rolling_data):
    import dtale.views as views

    no_pps = parse_version(platform.python_version()) < parse_version("3.6.0")
    test_data = pd.DataFrame(
        build_ts_data(), columns=["date", "security_id", "foo", "bar"]
    )
    test_data.loc[:, "baz"] = "baz"
    test_data, _ = views.format_data(test_data)
    with app.test_client() as c:
        build_data_inst({c.port: test_data})
        build_dtypes({c.port: views.build_dtypes_state(test_data)})
        params = dict(dateCol="date", cols=json.dumps(["foo", "bar"]), index=0)
        response = c.get("/dtale/scatter/{}".format(c.port), query_string=params)
        response_data = response.get_json()
        expected = dict(
            y="bar",
            stats={
                "pearson": 0.9999999999999999,
                "correlated": 5,
                "only_in_s0": 0,
                "only_in_s1": 0,
                "spearman": 0.9999999999999999,
                "pps": (
                    None
                    if no_pps
                    else {
                        "baseline_score": 1.2,
                        "case": "regression",
                        "is_valid_score": True,
                        "metric": "mean absolute error",
                        "model": "DecisionTreeRegressor()",
                        "model_score": 1.0,
                        "ppscore": 0.16666666666666663,
                        "x": "foo",
                        "y": "bar",
                    }
                ),
            },
            data={
                "all": {
                    "bar": [0, 1, 2, 3, 4],
                    "_corr_index": [0, 1, 2, 3, 4],
                    "x": [0, 1, 2, 3, 4],
                }
            },
            max={"bar": 4, "_corr_index": 4, "x": 4},
            min={"bar": 0, "_corr_index": 0, "x": 0},
            x="foo",
            date=" for 2000-01-01",
        )
        unittest.assertEqual(
            {k: v for k, v in response_data.items() if k != "code"},
            expected,
            "should return scatter",
        )
        unittest.assertEqual(response_data["code"], SCATTER_CODE)

        params["cols"] = json.dumps(["foo", "baz_baz"])
        params["dummyCols"] = json.dumps(["baz"])
        response = c.get("/dtale/scatter/{}".format(c.port), query_string=params)
        response_data = response.get_json()
        expected_data = [1] * len(response_data["data"]["all"]["baz_baz"])
        unittest.assertEqual(response_data["data"]["all"]["baz_baz"], expected_data)

    df, _ = views.format_data(rolling_data)
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        params = dict(
            dateCol="date",
            cols=json.dumps(["0", "1"]),
            index=699,
            rolling=True,
            window="4",
        )
        response = c.get("/dtale/scatter/{}".format(c.port), query_string=params)
        response_data = response.get_json()
        assert len(response_data["data"]["all"]["1"]) == 4
        assert sorted(response_data["data"]["all"]) == ["1", "_corr_index", "date", "x"]
        unittest.assertEqual(
            sorted(response_data["data"]["all"]["date"]),
            ["2019-11-28", "2019-11-29", "2019-11-30", "2019-12-01"],
            "should return scatter",
        )

    test_data = pd.DataFrame(
        build_ts_data(size=15001, days=1), columns=["date", "security_id", "foo", "bar"]
    )

    with app.test_client() as c:
        build_data_inst({c.port: test_data})
        build_dtypes({c.port: views.build_dtypes_state(test_data)})
        params = dict(dateCol="date", cols=json.dumps(["foo", "bar"]), date="20000101")
        response = c.get("/dtale/scatter/{}".format(c.port), query_string=params)
        response_data = response.get_json()
        expected = dict(
            stats={
                "correlated": 15001,
                "only_in_s0": 0,
                "only_in_s1": 0,
                "pearson": 1.0,
                "pps": (
                    None
                    if no_pps
                    else {
                        "baseline_score": 3736.0678,
                        "case": "regression",
                        "is_valid_score": True,
                        "metric": "mean absolute error",
                        "model": "DecisionTreeRegressor()",
                        "model_score": 2.2682,
                        "ppscore": 0.9993928911033145,
                        "x": "foo",
                        "y": "bar",
                    }
                ),
                "spearman": 1.0,
            },
            error="Dataset exceeds 15,000 records, cannot render scatter. Please apply filter...",
            traceback=CHART_POINTS_LIMIT,
        )
        unittest.assertEqual(
            {k: v for k, v in response_data.items() if k != "code"},
            expected,
            "should return scatter",
        )

    with app.test_client() as c:
        build_data_inst({c.port: test_data})
        build_dtypes({c.port: views.build_dtypes_state(test_data)})
        global_state.set_app_settings(dict(enable_custom_filters=True))
        settings = {c.port: {"query": "missing_col == 'blah'"}}
        build_settings(settings)
        params = dict(dateCol="date", cols=json.dumps(["foo", "bar"]), date="20000101")
        response = c.get("/dtale/scatter/{}".format(c.port), query_string=params)
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["error"],
            "name 'missing_col' is not defined",
            "should handle correlations exception",
        )


def _export_data():
    rng = np.random.RandomState(1)
    df = pd.DataFrame({"c{}".format(i): rng.normal(size=60) for i in range(10)})
    df["date"] = np.repeat(pd.date_range("2024-01-01", periods=12), 5)
    df["s"] = list("abc") * 20
    return df


def _load_export_data(c, df):
    import dtale.views as views

    build_data_inst({c.port: df})
    build_dtypes({c.port: views.build_dtypes_state(df)})


def _run_code(code, df):
    scope = {"df": df.copy()}
    exec(code, scope)
    return scope


@pytest.mark.unit
@pytest.mark.parametrize("missing", [False, True])
@pytest.mark.parametrize("encode_strings", [False, True])
def test_correlations_code_export(missing, encode_strings):
    df = _export_data()
    if missing:
        df.loc[3, "c1"] = np.nan
    with app.test_client() as c:
        _load_export_data(c, df)
        params = dict(encodeStrings="true") if encode_strings else {}
        resp = c.get(
            "/dtale/correlations/{}".format(c.port), query_string=params
        ).get_json()
        corr_data = _run_code(resp["code"], df)["corr_data"]

    # more than 8 columns, so that the list of columns is split over two lines
    expected = pd.DataFrame(resp["data"]).set_index("column").astype("float")
    assert len(expected) == (13 if encode_strings else 10)
    corr_data = corr_data.set_index("column")[expected.columns]
    assert list(corr_data.index) == list(expected.index)
    np.testing.assert_allclose(
        corr_data.values.astype("float"), expected.values, atol=1e-5
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "params",
    [
        {},
        dict(rollingWindow="4"),
        dict(rollingWindow="4", minPeriods="2"),
        dict(rolling="true", rollingWindow="4"),
        dict(rolling="true", rollingWindow="4", minPeriods="2"),
        dict(cols=json.dumps(["c0", "s_a"]), dummyCols=json.dumps(["s"])),
    ],
)
def test_correlations_ts_code_export(params):
    df = _export_data()
    if "rolling" in params:
        df = df.drop_duplicates("date").reset_index(drop=True)
    with app.test_client() as c:
        _load_export_data(c, df)
        resp = c.get(
            "/dtale/correlations-ts/{}".format(c.port),
            query_string=dict(
                dict(cols=json.dumps(["c0", "c1"]), dateCol="date"), **params
            ),
        ).get_json()
        assert resp["success"]
        corr_ts = _run_code(resp["code"], df)["corr_ts"]

    assert list(corr_ts.columns) == ["date", "corr"]
    np.testing.assert_allclose(
        corr_ts["corr"].fillna(0).values, resp["data"]["all"]["corr"], atol=1e-5
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "params",
    [
        {},
        dict(dateCol="date", index=3),
        dict(dateCol="date", index=5, rolling="true", window=4),
    ],
)
def test_scatter_code_export(params):
    df = _export_data()
    if "rolling" in params:
        df = df.drop_duplicates("date").reset_index(drop=True)
    with app.test_client() as c:
        _load_export_data(c, df)
        resp = c.get(
            "/dtale/scatter/{}".format(c.port),
            query_string=dict(dict(cols=json.dumps(["c0", "c1"])), **params),
        ).get_json()
        # ppscore is an optional dependency
        code = "\n".join(
            line for line in resp["code"].split("\n") if "ppscore" not in line
        )
        scope = _run_code(code, df)

    assert len(scope["scatter_data"]) == resp["stats"]["correlated"]
    np.testing.assert_allclose(scope["pearson"], resp["stats"]["pearson"])
    np.testing.assert_allclose(scope["spearman"], resp["stats"]["spearman"])
