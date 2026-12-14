import mock
import pandas as pd
import pytest
import sys

from dtale.app import build_app
from tests.dtale.test_views import URL
from tests.dtale import build_data_inst


@pytest.mark.skipif(sys.version_info >= (3, 10), reason="requires python 3.9 or lower")
@pytest.mark.parametrize("use_date_index", [False, True])
def test_matrix(use_date_index):
    import dtale.views as views

    real_matrix = views.msno.matrix
    figures = []

    def spy_matrix(*args, **kwargs):
        figures.append(real_matrix(*args, **kwargs))
        return figures[-1]

    # python 2.7 sorts dict keys, so fix the column order explicitly
    df = pd.DataFrame(
        {"complete": [1, 2, 3], "partial": [1, None, 3], "empty": [None] * 3},
        columns=["complete", "partial", "empty"],
    )
    query = {}
    if use_date_index:
        df["date"] = pd.date_range("2020-01-01", periods=len(df))
        query = {"date_index": "date", "freq": "D"}
    original_columns = list(df.columns)
    with build_app(url=URL).test_client() as c:
        build_data_inst({c.port: df})

        with mock.patch("dtale.views.msno.matrix", side_effect=spy_matrix):
            resp = c.get(
                "/dtale/missingno/matrix/{}".format(c.port), query_string=query
            )
        assert resp.content_type == "image/png"

    assert [label.get_text() for label in figures[0].get_xticklabels()] == [
        "complete (0.0% missing)",
        "partial (33.3% missing)",
        "empty (100.0% missing)",
    ]
    assert list(df.columns) == original_columns


@pytest.mark.skipif(sys.version_info >= (3, 10), reason="requires python 3.9 or lower")
def test_matrix_w_default_frequency():
    # the default frequency in the panel is BQ, which newer versions of pandas renamed
    df = pd.DataFrame(
        {"value": [1, None, 3], "date": pd.date_range("2020-01-01", periods=3)}
    )
    with build_app(url=URL).test_client() as c:
        build_data_inst({c.port: df})

        resp = c.get(
            "/dtale/missingno/matrix/{}".format(c.port),
            query_string={"date_index": "date", "freq": "BQ"},
        )
        assert resp.content_type == "image/png"


@pytest.mark.skipif(sys.version_info >= (3, 10), reason="requires python 3.9 or lower")
def test_matrix_w_repeated_dates_and_frequency():
    # missingno fails with an unhelpful message when several rows share a date
    df = pd.DataFrame(
        {
            "value": [1, None, 3, 4],
            "date": pd.to_datetime(
                ["2020-01-01", "2020-01-01", "2020-01-02", "2020-01-03"]
            ),
        }
    )
    with build_app(url=URL).test_client() as c:
        build_data_inst({c.port: df})

        resp = c.get(
            "/dtale/missingno/matrix/{}".format(c.port),
            query_string={"date_index": "date", "freq": "D"},
        )
        assert resp.content_type != "image/png"
        error = resp.get_json()["error"]
        assert "unique dates" in error and "'date'" in error and "1 repeated" in error

        # without a frequency repeated dates are fine
        resp = c.get(
            "/dtale/missingno/matrix/{}".format(c.port),
            query_string={"date_index": "date"},
        )
        assert resp.content_type == "image/png"


@pytest.mark.skipif(sys.version_info >= (3, 10), reason="requires python 3.9 or lower")
def test_matrix_w_arrow_date_index():
    pytest.importorskip("pyarrow")
    if not hasattr(pd, "ArrowDtype"):
        pytest.skip("pandas does not support Arrow-backed dtypes")

    # an Arrow-backed timestamp column becomes a plain Index, which missingno rejects
    df = pd.DataFrame(
        {"value": [1, None, 3], "date": pd.date_range("2020-01-01", periods=3)}
    )
    df["date"] = df["date"].astype("timestamp[ns][pyarrow]")
    with build_app(url=URL).test_client() as c:
        build_data_inst({c.port: df})

        resp = c.get(
            "/dtale/missingno/matrix/{}".format(c.port),
            query_string={"date_index": "date", "freq": "D"},
        )
        assert resp.content_type == "image/png"


@pytest.mark.skipif(sys.version_info >= (3, 10), reason="requires python 3.9 or lower")
def test_bar():
    import dtale.views as views

    df, _ = views.format_data(pd.DataFrame(dict(a=[1, 2, 3, 4, 5, 6])))
    with build_app(url=URL).test_client() as c:
        build_data_inst({c.port: df})

        resp = c.get("/dtale/missingno/bar/{}".format(c.port))
        assert resp.content_type == "image/png"


@pytest.mark.skipif(sys.version_info >= (3, 10), reason="requires python 3.9 or lower")
def test_heatmap():
    import dtale.views as views

    df, _ = views.format_data(pd.DataFrame(dict(a=[1, 2, 3, 4, 5, 6])))
    with build_app(url=URL).test_client() as c:
        build_data_inst({c.port: df})

        resp = c.get("/dtale/missingno/heatmap/{}".format(c.port))
        assert resp.content_type == "image/png"


@pytest.mark.skipif(sys.version_info >= (3, 10), reason="requires python 3.9 or lower")
def test_dendrogram(rolling_data):
    import dtale.views as views

    df, _ = views.format_data(rolling_data)
    with build_app(url=URL).test_client() as c:
        build_data_inst({c.port: df})

        resp = c.get("/dtale/missingno/dendrogram/{}".format(c.port))
        assert resp.content_type == "image/png"
