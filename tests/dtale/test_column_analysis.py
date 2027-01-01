import mock
import numpy as np
import os
import pandas as pd
import pytest
from scipy import stats

import dtale.global_state as global_state

from tests.dtale.test_views import app
from tests import ExitStack
from tests.dtale import build_data_inst, build_settings, build_dtypes

HISTOGRAM_CODE = open(
    os.path.join(os.path.dirname(__file__), "..", "data/histogram_code.txt")
).read()


@pytest.mark.unit
def test_get_column_analysis(unittest, test_data):
    import dtale.views as views

    with app.test_client() as c:
        with ExitStack():
            build_data_inst({c.port: test_data})
            build_dtypes({c.port: views.build_dtypes_state(test_data)})
            build_settings({c.port: {}})
            global_state.set_app_settings(dict(enable_custom_filters=True))
            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(col="foo", filtered="true"),
            )
            response_data = response.get_json()
            expected = dict(
                labels=[
                    "0.55",
                    "0.60",
                    "0.65",
                    "0.70",
                    "0.75",
                    "0.80",
                    "0.85",
                    "0.90",
                    "0.95",
                    "1.00",
                    "1.05",
                    "1.10",
                    "1.15",
                    "1.20",
                    "1.25",
                    "1.30",
                    "1.35",
                    "1.40",
                    "1.45",
                    "1.50",
                ],
                data=[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 50, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                desc={
                    "count": "50",
                    "std": "0",
                    "min": "1",
                    "max": "1",
                    "50%": "1",
                    "25%": "1",
                    "75%": "1",
                    "mean": "1",
                    "missing_ct": "0",
                    "missing_pct": 0.0,
                    "total_count": "50",
                    "kurt": 0.0,
                    "skew": 0.0,
                },
                chart_type="histogram",
                dtype="int64",
                query="",
                timestamp=response_data["timestamp"],
            )
            unittest.assertEqual(
                {k: v for k, v in response_data.items() if k not in ["code", "cols"]},
                expected,
                "should return 20-bin histogram for foo",
            )
            unittest.assertEqual(response_data["code"], HISTOGRAM_CODE)

            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(col="foo", bins=5, filtered="true"),
            )
            response_data = response.get_json()
            expected = dict(
                labels=["0.7", "0.9", "1.1", "1.3", "1.5"],
                data=[0, 0, 50, 0, 0],
                desc={
                    "count": "50",
                    "std": "0",
                    "min": "1",
                    "max": "1",
                    "50%": "1",
                    "25%": "1",
                    "75%": "1",
                    "mean": "1",
                    "missing_ct": "0",
                    "missing_pct": 0.0,
                    "total_count": "50",
                    "kurt": 0.0,
                    "skew": 0.0,
                },
                chart_type="histogram",
                dtype="int64",
                query="",
                timestamp=response_data["timestamp"],
            )
            unittest.assertEqual(
                {k: v for k, v in response_data.items() if k not in ["code", "cols"]},
                expected,
                "should return 5-bin histogram for foo",
            )
            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(col="foo", bins=5, target="baz", filtered="true"),
            )
            response_data = response.get_json()
            assert len(response_data["targets"])
            assert response_data["targets"][0]["target"] == "baz"

            global_state.set_settings(c.port, dict(query="security_id > 10"))
            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(col="foo", bins=5, filtered="true"),
            )
            response_data = response.get_json()
            expected = dict(
                labels=["0.7", "0.9", "1.1", "1.3", "1.5"],
                data=[0, 0, 39, 0, 0],
                desc={
                    "count": "39",
                    "std": "0",
                    "min": "1",
                    "max": "1",
                    "50%": "1",
                    "25%": "1",
                    "75%": "1",
                    "mean": "1",
                    "missing_ct": "0",
                    "missing_pct": 0.0,
                    "total_count": "39",
                    "kurt": 0.0,
                    "skew": 0.0,
                },
                chart_type="histogram",
                dtype="int64",
                query="security_id > 10",
                timestamp=response_data["timestamp"],
            )
            unittest.assertEqual(
                {k: v for k, v in response_data.items() if k not in ["code", "cols"]},
                expected,
                "should return a filtered 5-bin histogram for foo",
            )
            global_state.set_settings(c.port, {})
            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(
                    col="foo", type="value_counts", top=2, filtered="true"
                ),
            )
            response_data = response.get_json()
            assert response_data["chart_type"] == "value_counts"

            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(
                    col="foo",
                    type="value_counts",
                    ordinalCol="bar",
                    ordinalAgg="mean",
                    filtered="true",
                ),
            )
            response_data = response.get_json()
            assert "ordinal" in response_data

            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(
                    col="foo",
                    type="value_counts",
                    ordinalCol="bar",
                    ordinalAgg="pctsum",
                    filtered="true",
                ),
            )
            response_data = response.get_json()
            assert "ordinal" in response_data

            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(
                    col="bar",
                    type="categories",
                    categoryCol="foo",
                    categoryAgg="mean",
                    filtered="true",
                ),
            )
            response_data = response.get_json()
            assert "count" in response_data

            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(
                    col="bar",
                    type="categories",
                    categoryCol="foo",
                    categoryAgg="pctsum",
                    filtered="true",
                ),
            )
            response_data = response.get_json()
            assert "count" in response_data

    with app.test_client() as c:
        with ExitStack() as stack:
            build_data_inst({c.port: test_data})
            stack.enter_context(
                mock.patch(
                    "numpy.histogram",
                    mock.Mock(side_effect=Exception("histogram failure")),
                )
            )

            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(col="foo", filtered="true"),
            )
            response_data = response.get_json()
            unittest.assertEqual(
                response_data["error"],
                "histogram failure",
                "should handle histogram exception",
            )


@pytest.mark.unit
def test_probability_histogram(unittest, test_data):
    import dtale.views as views

    with app.test_client() as c:
        with ExitStack():
            build_data_inst({c.port: test_data})
            build_dtypes({c.port: views.build_dtypes_state(test_data)})
            build_settings({c.port: {}})
            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string=dict(col="foo", density="true"),
            )
            response_data = response.get_json()
            assert response.status_code == 200
            assert "np.histogram(s['foo'], density=True)" in response_data["code"]


@pytest.mark.unit
def test_get_column_analysis_word_value_count(unittest):
    df = pd.DataFrame(dict(a=["a b c", "d e f", "g h i"], b=[3, 4, 5]))
    with app.test_client() as c:
        build_data_inst({c.port: df})
        settings = {c.port: {}}
        build_settings(settings)
        response = c.get(
            "/dtale/column-analysis/{}".format(c.port),
            query_string=dict(col="a", type="word_value_counts"),
        )
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["labels"], ["a", "b", "c", "d", "e", "f", "g", "h", "i"]
        )
        response = c.get(
            "/dtale/column-analysis/{}".format(c.port),
            query_string=dict(
                col="a",
                type="word_value_counts",
                ordinalCol="b",
                ordinalAgg="mean",
                cleaner="underscore_to_space",
            ),
        )
        response_data = response.get_json()
        unittest.assertEqual(response_data["ordinal"], [3, 3, 3, 4, 4, 4, 5, 5, 5])

        response = c.get(
            "/dtale/column-analysis/{}".format(c.port),
            query_string=dict(
                col="a", type="word_value_counts", ordinalCol="b", ordinalAgg="pctsum"
            ),
        )
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["ordinal"],
            [
                0.083333,
                0.083333,
                0.083333,
                0.111111,
                0.111111,
                0.111111,
                0.138889,
                0.138889,
                0.138889,
            ],
        )


@pytest.mark.unit
@pytest.mark.parametrize("param", ["cleaners", "cleaner"])
def test_value_counts_with_cleaners(param):
    import dtale.views as views

    df = pd.DataFrame(
        dict(a=["foo_bar", "foo bar", "foo bar!", "baz", None], b=[1, 2, 3, 4, 5])
    )
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        build_settings({c.port: {}})

        def load(**params):
            params = dict(
                {"col": "a", param: "underscore_to_space,drop_punctuation"}, **params
            )
            response = c.get(
                "/dtale/column-analysis/{}".format(c.port), query_string=params
            ).get_json()
            assert "error" not in response
            scope = dict(df=df.copy())
            exec(response["code"], scope)
            return response, scope

        response, _ = load(type="value_counts")
        assert response["labels"] == ["foo bar", "baz"]
        assert response["data"] == [3, 1]

        response, _ = load(type="word_value_counts")
        assert response["labels"] == ["bar", "foo", "baz"]
        assert response["data"] == [3, 3, 1]

        response, _ = load(type="frequency")
        assert response["data"]["a"] == ["foo bar", "Missing", "baz"]

        # the ordinal is aggregated for the cleaned values
        for agg, expected in [("sum", [4, 6]), ("pctsum", [0.4, 0.6])]:
            response, scope = load(type="value_counts", ordinalCol="b", ordinalAgg=agg)
            assert response["labels"] == ["baz", "foo bar"]
            assert response["ordinal"] == expected
            assert scope["chart"]["ordinal"].tolist() == expected

        response, scope = load(
            type="word_value_counts", ordinalCol="b", ordinalAgg="max"
        )
        assert dict(zip(response["labels"], response["ordinal"])) == {
            "foo": 3,
            "bar": 3,
            "baz": 4,
        }
        assert scope["chart"]["ordinal"].tolist() == response["ordinal"]


@pytest.mark.unit
def test_get_column_analysis_kde():
    import dtale.views as views

    df = pd.DataFrame(dict(a=np.random.randn(100)))
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        settings = {c.port: {}}
        build_settings(settings)
        response = c.get(
            "/dtale/column-analysis/{}".format(c.port),
            query_string=dict(col="a", type="histogram", bins=50),
        )
        response_data = response.get_json()
        assert len(response_data["kde"]) == 51


@pytest.mark.unit
def test_get_column_analysis_geolocation(unittest):
    df = pd.DataFrame(dict(a=[1, 2, 3], b=[3, 4, 5]))
    with app.test_client() as c:
        build_data_inst({c.port: df})
        settings = {c.port: {}}
        build_settings(settings)
        response = c.get(
            "/dtale/column-analysis/{}".format(c.port),
            query_string=dict(col="a", type="geolocation", latCol="a", lonCol="b"),
        )
        response_data = response.get_json()
        unittest.assertEqual(response_data["lat"], [1, 2, 3])
        unittest.assertEqual(response_data["lon"], [3, 4, 5])


@pytest.mark.unit
def test_get_column_analysis_qq():
    import dtale.views as views

    df = pd.DataFrame(dict(a=np.random.normal(loc=20, scale=5, size=100)))
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        settings = {c.port: {}}
        build_settings(settings)
        response = c.get(
            "/dtale/column-analysis/{}".format(c.port),
            query_string=dict(col="a", type="qq"),
        )
        response_data = response.get_json()
        assert all(len(response_data[prop]) == 100 for prop in ["x", "y", "x2", "y2"])


def run_analysis_code(df, **params):
    import dtale.views as views

    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        build_settings({c.port: {}})
        response = c.get(
            "/dtale/column-analysis/{}".format(c.port), query_string=params
        ).get_json()
    assert "error" not in response
    scope = dict(df=df.copy())
    exec(response["code"], scope)
    return response, scope["figure"]


def dates_data():
    dates = pd.date_range("2020-01-01 00:00:00.5", periods=12, freq="7h")
    return pd.DataFrame(
        dict(
            date=dates.where(np.arange(12) != 5),
            num=np.arange(12) % 5,
            text=list("xyz" * 4),
        )
    )


@pytest.mark.unit
@pytest.mark.parametrize("col", ["date", "num"])
@pytest.mark.parametrize("target", ["text", "num", "date"])
def test_histogram_code_with_target(col, target):
    if col == target:
        pytest.skip("a column can't be its own target")
    response, figure = run_analysis_code(
        dates_data(), col=col, type="histogram", bins=4, target=target
    )
    assert [list(bar.y) for bar in figure.data] == [
        t["data"] for t in response["targets"]
    ]
    assert list(figure.data[0].x) == response["labels"]


@pytest.mark.unit
def test_histogram_code_with_dates():
    response, figure = run_analysis_code(
        dates_data(), col="date", type="histogram", bins=4
    )
    assert list(figure.data[0].y) == response["data"]
    np.testing.assert_allclose(
        figure.data[0].x, [float(label) for label in response["labels"]]
    )


@pytest.mark.unit
def test_qq_code_with_dates():
    response, figure = run_analysis_code(dates_data(), col="date", type="qq")
    np.testing.assert_allclose(figure.data[0].y, response["y"])


@pytest.mark.unit
def test_get_column_analysis_frequency(unittest):
    import dtale.views as views

    df = pd.DataFrame(
        dict(
            a=[1, 1, 1, 1, 2, 2, 2, 2],
            b=[3, 3, 4, 4, 5, 5, 6, 6],
            c=[1, 2, 3, 4, 5, 6, 7, 8],
        )
    )
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        settings = {c.port: {}}
        build_settings(settings)
        response = c.get(
            "/dtale/column-analysis/{}".format(c.port),
            query_string=dict(col="a", type="frequency"),
        )
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["data"],
            {"Frequency": [4, 4], "Percent": [50.0, 50.0], "a": [1, 2]},
        )

        response = c.get(
            "/dtale/column-analysis/{}".format(c.port),
            query_string=dict(col="a", type="frequency", splits="b"),
        )
        response_data = response.get_json()
        unittest.assertEqual(
            response_data["data"],
            {
                "Frequency": [2, 2, 2, 2],
                "Percent": [50.0, 50.0, 50.0, 50.0],
                "a": [1, 1, 2, 2],
                "b": [3, 4, 5, 6],
            },
        )


@pytest.mark.unit
@pytest.mark.parametrize(
    "values,cleaner,expected",
    [
        ([True, True, False], None, {"True": 2, "False": 1}),
        ([1.123456, 1.123456, 2.5], None, {1.12: 2, 2.5: 1}),
        ([1.5, 1.5, None], None, {"1.5": 2, "Missing": 1}),
        (
            pd.to_datetime(["2020-01-01", "2020-01-01", None]),
            None,
            {"2020-01-01": 2, "Missing": 1},
        ),
        (["a1", "a2", None], "drop_numbers", {"a": 2, "Missing": 1}),
        (["a", "a", None], None, {"a": 2, "Missing": 1}),
        (pd.Categorical(["a", "a", None]), None, {"a": 2, "Missing": 1}),
        (pd.Categorical(["a", "Missing", None]), None, {"a": 1, "Missing": 2}),
    ],
    ids=[
        "bool",
        "float",
        "float_missing",
        "date",
        "cleaner",
        "string",
        "category",
        "category_named_missing",
    ],
)
def test_frequency_with_splits_keeps_every_row(values, cleaner, expected):
    import dtale.views as views

    df = pd.DataFrame(dict(a=values, b=["x", "y", "x"]))
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        build_settings({c.port: {}})
        for splits in [None, "b"]:
            params = dict(col="a", type="frequency", cleaner=cleaner, splits=splits)
            response = c.get(
                "/dtale/column-analysis/{}".format(c.port),
                query_string={k: v for k, v in params.items() if v},
            ).get_json()
            assert "error" not in response
            totals = dict.fromkeys(response["data"]["a"], 0)
            for value, frequency in zip(
                response["data"]["a"], response["data"]["Frequency"]
            ):
                totals[value] += frequency
            assert totals == expected

            # the exported code counts every row too
            scope = dict(df=df.copy())
            exec(response["code"], scope)
            assert scope["result"]["Frequency"].sum() == len(df)


@pytest.mark.unit
def test_histogram_with_narrow_bins():
    import dtale.views as views

    df = pd.DataFrame(dict(a=np.linspace(0, 1e-12, 50)))
    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        build_settings({c.port: {}})
        response = c.get(
            "/dtale/column-analysis/{}".format(c.port), query_string=dict(col="a")
        ).get_json()
        counts, edges = np.histogram(df["a"], bins=20)
        assert response["data"] == list(counts)
        assert len(set(response["labels"])) == 20
        assert [float(label) for label in response["labels"]] == list(edges[1:])


def load_histogram(df, **params):
    import dtale.views as views

    with app.test_client() as c:
        build_data_inst({c.port: df})
        build_dtypes({c.port: views.build_dtypes_state(df)})
        build_settings({c.port: {}})
        response = c.get(
            "/dtale/column-analysis/{}".format(c.port),
            query_string=dict(col="a", type="histogram", **params),
        ).get_json()
    assert "error" not in response
    return response


@pytest.mark.unit
@pytest.mark.parametrize("scale", [1e-6, 1, 1e5, 1e12])
def test_histogram_densities_of_any_size(scale):
    df = pd.DataFrame(dict(a=np.array([1, 2, 2, 3, 3, 3, 4, 4, 5]) * scale))
    response = load_histogram(df, density="true")
    densities, bounds = np.histogram(df["a"], density=True)
    np.testing.assert_allclose(response["data"], densities, rtol=1e-5)

    kde = stats.gaussian_kde(df["a"])(bounds)
    np.testing.assert_allclose(response["kde"], kde, rtol=1e-5)


@pytest.mark.unit
@pytest.mark.parametrize("target", [None, "b"])
def test_histogram_with_infinite_values(target):
    df = pd.DataFrame(
        dict(a=[1.0, 2.0, np.inf, 2.5, -np.inf, np.nan], b=list("xxyyxy"))
    )
    params = dict(target=target) if target else {}
    response = load_histogram(df, bins=3, **params)
    if target:
        assert [t["data"] for t in response["targets"]] == [[1, 1, 0], [0, 0, 1]]
    else:
        assert response["data"] == [1, 0, 2]
        scope = dict(df=df.copy())
        exec(response["code"], scope)
        assert list(scope["figure"].data[0].y) == response["data"]
    # the description still covers every value
    assert response["desc"]["total_count"] == "5"


@pytest.mark.unit
@pytest.mark.parametrize("values", [[1.5], [1.5, np.nan], [2, 2, 2]])
def test_histogram_without_kde(values):
    df = pd.DataFrame(dict(a=values))
    response = load_histogram(df)
    assert sum(response["data"]) == df["a"].count()
    assert "kde" not in response

    scope = dict(df=df.copy())
    exec(response["code"], scope)
    assert [trace.name for trace in scope["figure"].data] == ["Histogram"]
