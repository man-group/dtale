import time
from collections import namedtuple

import mock
import numpy as np
import pandas as pd
import pytest
from six import PY3

from dtale.pandas_util import is_pandas3
import dtale.utils as utils
from tests import ExitStack


def build_req_tuple(args):
    req = namedtuple("req", "args")
    return req(args)


@pytest.mark.unit
def test_getters(builtin_pkg):
    req = build_req_tuple(
        {
            "int": "1",
            "empty_int": "",
            "str": "hello",
            "empty_str": "",
            "bool": "true",
            "float": "1.1",
        }
    )
    val = utils.get_str_arg(req, "str")
    assert isinstance(val, str) and val == "hello"
    val = utils.get_str_arg(req, "str_def", default="def")
    assert val == "def"
    val = utils.get_str_arg(req, "empty_str")
    assert val is None
    with mock.patch("{}.str".format(builtin_pkg), mock.Mock(side_effect=Exception)):
        val = utils.get_str_arg(req, "str", default="def")
        assert val == "def"
    val = utils.get_int_arg(req, "int")
    assert isinstance(val, int) and val == 1
    val = utils.get_int_arg(req, "int_def", default=2)
    assert val == 2
    val = utils.get_int_arg(req, "empty_int")
    assert val is None
    with mock.patch("{}.int".format(builtin_pkg), mock.Mock(side_effect=Exception)):
        val = utils.get_int_arg(req, "int", default=2)
        assert val == 2
    val = utils.get_bool_arg(req, "bool")
    assert isinstance(val, bool) and val

    val = utils.get_float_arg(req, "float")
    assert isinstance(val, float) and val == 1.1
    val = utils.get_float_arg(req, "int_def", default=2.0)
    assert val == 2.0
    val = utils.get_float_arg(req, "empty_float")
    assert val is None
    with mock.patch("{}.float".format(builtin_pkg), mock.Mock(side_effect=Exception)):
        val = utils.get_float_arg(req, "float", default=2.0)
        assert val == 2


@pytest.mark.unit
def test_formatters(unittest):
    formatters = utils.JSONFormatter()
    formatters.add_string(0, name="str")
    formatters.add_int(1, name="int")
    formatters.add_float(2, name="float")
    formatters.add_date(3, name="date")
    formatters.add_timestamp(4, name="timestamp")
    formatters.add_json(5, name="json")
    formatters.add_date(6, name="ts_date")

    date = pd.Timestamp("20180430").tz_localize("US/Eastern")
    timestamp = pd.Timestamp("20180430 12:36:44.000001").tz_localize("US/Eastern")
    data = [["hello", 1, 1.6666666, date, date, {"a": 1}, timestamp]]
    unittest.assertEqual(
        formatters.format_dicts(data),
        [
            {
                "int": 1,
                "date": "2018-04-30",
                "float": 1.666667,
                "str": "hello",
                "timestamp": utils.json_timestamp(date),
                "json": {"a": 1},
                "ts_date": "2018-04-30 12:36:44.000001",
            }
        ],
    )
    bad_data = [[None, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan]]
    unittest.assertEqual(
        formatters.format_dicts(bad_data),
        [
            {
                "int": "",
                "date": "",
                "float": "",
                "str": "",
                "timestamp": "",
                "json": None,
                "ts_date": "",
            }
        ],
    )
    bad_data = [["hello", "hello", "hello", "hello", "hello", "hello", "hello"]]
    unittest.assertEqual(
        formatters.format_dicts(bad_data),
        [
            {
                "int": "",
                "date": "",
                "float": "",
                "str": "hello",
                "timestamp": "",
                "json": "hello",
                "ts_date": "",
            }
        ],
    )

    list_data = pd.DataFrame(
        data,
        columns=["str", "int", "float", "date", "timestamp", "json", "ts_date"],
    )
    unittest.assertEqual(
        formatters.format_lists(list_data),
        {
            "int": [1],
            "timestamp": [utils.json_timestamp(list_data["timestamp"].values[0])],
            "float": [1.666667],
            "ts_date": ["2018-04-30 16:36:44.000001"],
            "json": [{"a": 1}],
            "str": ["hello"],
            "date": ["2018-04-30 04:00:00"],
        },
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "value, precision, expected",
    [(0.0, 0, "0"), (9.9, 0, "10"), (-1000.0, 0, "-1,000"), (10.5, 2, "10.5")],
)
def test_json_float_preserves_integer_zeroes(value, precision, expected):
    assert utils.json_float(value, precision=precision, as_string=True) == expected


@pytest.mark.unit
def test_format_grid(unittest):
    output = utils.format_grid(
        pd.DataFrame([dict(a=1, b="foo", c=3.5, d=pd.Timestamp("20190101"))])
    )
    unittest.assertEqual(
        output,
        {
            "results": [{"a": 1, "c": 3.5, "b": "foo", "d": "2019-01-01"}],
            "columns": [
                {"dtype": "int64", "name": "a"},
                {"dtype": "string", "name": "b"},
                {"dtype": "float64", "name": "c"},
                {
                    "dtype": "datetime64[{}]".format("us" if is_pandas3() else "ns"),
                    "name": "d",
                },
            ],
        },
        "should format dataframe correctly",
    )


@pytest.mark.unit
def test_make_list():
    assert utils.make_list(None) == []
    assert utils.make_list([1]) == [1]
    assert utils.make_list(1) == [1]


@pytest.mark.unit
def test_dict_merge():
    assert utils.dict_merge(dict(a=1), dict(b=2)) == dict(a=1, b=2)
    assert utils.dict_merge(dict(a=1), dict(a=2)) == dict(a=2)
    assert utils.dict_merge(None, dict(b=2)) == dict(b=2)
    assert utils.dict_merge(dict(a=1), None) == dict(a=1)


@pytest.mark.unit
def test_classify_type():
    assert utils.classify_type("string") == "S"
    assert utils.classify_type("boolean") == "B"
    assert utils.classify_type("float64") == "F"
    assert utils.classify_type("integer64") == "I"
    assert utils.classify_type("timestamp") == "D"
    assert utils.classify_type("timedelta") == "TD"
    assert utils.classify_type("foo") == "S"
    # interval starts with int but is not numeric
    assert utils.classify_type("interval[int64, right]") == "S"
    assert utils.classify_type("int64") == "I"
    assert utils.classify_type("uint8") == "I"


@pytest.mark.unit
def test_find_dtype():
    assert utils.find_dtype(pd.Series([1, 2])) == "int64"
    assert utils.find_dtype(pd.Series([1.5, 2.5])) == "float64"
    assert utils.find_dtype(pd.Series(["a", "b"], dtype=object)) == "string"

    # pandas 3 defaults to a NaN-backed string dtype that pandas itself names "str"
    try:
        str_dtype = pd.StringDtype(na_value=np.nan)
    except (AttributeError, TypeError):
        # pandas before 1.0 has no StringDtype, and before 2.3 it cannot be NaN-backed
        pytest.skip("requires pandas 2.3 or higher")
    series = pd.Series(["a", "b"], dtype=str_dtype)
    assert series.dtype.name == "str"
    assert utils.find_dtype(series) == "string"
    assert utils.classify_type(utils.find_dtype(series)) == "S"


@pytest.mark.unit
def test_normalize_freq():
    # pandas 2.2 renamed several offset aliases and pandas 3 removed the old names
    with mock.patch("dtale.pandas_util.check_pandas_version", return_value=True):
        for old, new in [
            ("M", "ME"),
            ("Q", "QE"),
            ("BQ", "BQE"),
            ("Y", "YE"),
            ("BH", "bh"),
            ("H", "h"),
            ("T", "min"),
            ("2M", "2ME"),
            ("Q-JAN", "QE-JAN"),
        ]:
            assert utils.normalize_freq(old) == new
        # aliases that were not renamed, and the new names themselves, are left alone
        for same in ["B", "D", "W", "W-MON", "MS", "QS", "YS", "ME", "h", "ms"]:
            assert utils.normalize_freq(same) == same
        assert utils.normalize_freq(None) is None
        assert utils.normalize_freq("") == ""

    with mock.patch("dtale.pandas_util.check_pandas_version", return_value=False):
        assert utils.normalize_freq("M") == "M"
        assert utils.normalize_freq("BQ") == "BQ"


@pytest.mark.unit
@pytest.mark.parametrize(
    "freq",
    ["B", "C", "D", "W", "M", "SM", "BM", "CBM", "MS", "SMS", "BMS", "CBMS"]
    + ["Q", "BQ", "QS", "BQS", "Y", "BY", "YS", "BYS", "BH", "H", "T", "S", "L"]
    + ["U", "N"],
)
def test_normalize_freq_is_valid_for_installed_pandas(freq):
    # every frequency offered by the missing analysis panel must parse with this pandas version
    pd.tseries.frequencies.to_offset(utils.normalize_freq(freq))


@pytest.mark.unit
def test_build_url():
    assert utils.build_url(8080, "localhost") == "http://localhost:8080"
    assert utils.build_url(8080, "http://localhost") == "http://localhost:8080"
    assert utils.build_url(8080, "https://localhost") == "https://localhost:8080"


@pytest.mark.unit
def test_get_host():
    with mock.patch("socket.gethostname", mock.Mock(return_value="test")), mock.patch(
        "socket.gethostbyname", mock.Mock(return_value="127.0.0.1")
    ):
        assert utils.get_host() == "test"
    with mock.patch("socket.gethostbyname", mock.Mock(return_value="127.0.0.1")):
        assert utils.get_host("test") == "test"
    with mock.patch(
        "socket.gethostname", mock.Mock(return_value="http://test")
    ), mock.patch("socket.gethostbyname", mock.Mock(side_effect=Exception)):
        assert utils.get_host() == "localhost"
    with mock.patch("socket.gethostbyname", mock.Mock(side_effect=Exception)):
        with pytest.raises(Exception) as error:
            utils.get_host("test")
        assert str(error.value).startswith("Hostname (test) is not recognized")


@pytest.mark.unit
def test_json_string(builtin_pkg):
    assert utils.json_string(None, nan_display="nan") == "nan"
    assert utils.json_string("\u25b2") is not None

    class MockStr(object):
        def __init__(self, string=""):
            raise Exception("test")

    class MockLogger(object):
        def exception(self, v):
            pass

    with ExitStack() as stack:
        stack.enter_context(
            mock.patch("{}.str".format(builtin_pkg), mock.Mock(side_effect=MockStr))
        )
        stack.enter_context(mock.patch("dtale.utils.logger", MockLogger()))
        assert utils.json_string("blah", nan_display="nan") == "nan"


@pytest.mark.unit
def test_json_string2(builtin_pkg):
    class MockLogger(object):
        def exception(self, v):
            pass

    class MockStr(object):
        def __init__(self, string=""):
            if PY3:
                raise UnicodeEncodeError("", "", 0, 0, "")
            else:
                raise UnicodeEncodeError("", "", 0, 0, "")

    class TestStr(object):
        def encode(self, encoding=None, errors=None):
            pass

    with ExitStack() as stack:
        stack.enter_context(
            mock.patch("{}.str".format(builtin_pkg), mock.Mock(side_effect=MockStr))
        )
        stack.enter_context(mock.patch("dtale.utils.logger", MockLogger()))
        utils.json_string(TestStr(), nan_display="nan")


@pytest.mark.unit
def test_coord_type():
    df = pd.DataFrame(
        dict(
            lat=[1.0, 2.0, 3.0],
            lon=[4.0, 5.0, 6.0],
            c=[7.0, 8.0, 9.0],
            d=["a", "b", "c"],
        )
    )
    assert utils.coord_type(df["lat"]) == "lat"
    assert utils.coord_type(df["lon"]) == "lon"
    assert utils.coord_type(df["c"]) is None
    assert utils.coord_type(df["d"]) is None


@pytest.mark.unit
def test_format_data_tuple_columns():
    """Test format_data with tuple column names (covers utils.py lines 880-885)."""
    df = pd.DataFrame({("Col0", "sum"): [1, 2, 3], ("Col1", "mean"): [4.0, 5.0, 6.0]})
    result, index = utils.format_data(df)
    assert "Col0_sum" in result.columns
    assert "Col1_mean" in result.columns


@pytest.mark.unit
def test_format_data_tuple_columns_with_empty():
    """Test format_data with tuple columns containing empty values."""
    df = pd.DataFrame({("Col0", ""): [1, 2, 3], ("Col1", "mean"): [4.0, 5.0, 6.0]})
    result, index = utils.format_data(df)
    assert "Col0" in result.columns
    assert "Col1_mean" in result.columns


@pytest.mark.unit
def test_format_data_period_column():
    """Test format_data with a period column (covers utils.py lines 909-912)."""
    dates = pd.period_range("2020-01-01", periods=3, freq="D")
    df = pd.DataFrame({"period_col": dates, "val": [1, 2, 3]})
    result, index = utils.format_data(df)
    assert result["period_col"].dtype.kind == "M"  # datetime


@pytest.mark.unit
@pytest.mark.parametrize("dtype", ["period[M]", "object"])
def test_format_data_period_column_with_missing_value(dtype):
    periods = pd.Series([pd.Period("2024-02", freq="M"), pd.NaT], dtype=dtype)
    result, _ = utils.format_data(pd.DataFrame({"month": periods}))

    assert result["month"].dtype.kind == "M"
    assert result["month"].iloc[0] == pd.Timestamp("2024-02-01")
    assert pd.isna(result["month"].iloc[1])


@pytest.mark.unit
def test_format_data_timezone_column():
    """Test format_data with timezone-aware datetime column (covers utils.py lines 914-916)."""
    dates = pd.date_range("2020-01-01", periods=3, freq="D", tz="US/Eastern")
    df = pd.DataFrame({"dt_col": dates, "val": [1, 2, 3]})
    result, index = utils.format_data(df)
    assert result["dt_col"].dt.tz is None


@pytest.mark.unit
def test_format_data_complex_dtype():
    """Test format_data with complex data types like lists (covers utils.py lines 906-908)."""
    df = pd.DataFrame({"list_col": [[1, 2], [3, 4], [5, 6]], "val": [1, 2, 3]})
    result, index = utils.format_data(df)
    # List column should be converted to string type
    assert (
        "str" in str(result["list_col"].dtype).lower()
        or result["list_col"].dtype == object
    )


@pytest.mark.unit
def test_format_data_inplace():
    """Test format_data with inplace=True (covers utils.py line 875)."""
    df = pd.DataFrame({"a": [1, 2, 3]})
    df.index.name = "index"
    df = df.reset_index()
    result, index = utils.format_data(df, inplace=True)
    assert "index" not in result.columns


@pytest.mark.unit
def test_format_data_preserves_user_index_column():
    """A user column named "index" must not be dropped as the generated one."""
    df = pd.DataFrame({"index": [10, 20], "level_0": [30, 40], "a": [1, 2]})
    result, index = utils.format_data(df)
    assert result["index"].tolist() == [10, 20]
    assert result["level_0"].tolist() == [30, 40]
    assert result["a"].tolist() == [1, 2]


@pytest.mark.unit
@pytest.mark.skipif(not hasattr(time, "tzset"), reason="requires time.tzset")
@pytest.mark.parametrize("tz", ["UTC", "America/New_York", "Australia/Lord_Howe"])
def test_json_timestamps(tz, monkeypatch):
    def by_element(s):
        return s.apply(lambda x: utils.json_timestamp(x, np.nan))

    with monkeypatch.context() as m:
        m.setenv("TZ", tz)
        time.tzset()
        dates = pd.Series(
            pd.date_range("2024-01-01 00:07:00.123456", "2025-01-01", freq="37min"),
            name="dates",
        )
        missing = dates.copy()
        missing[::7] = pd.NaT
        for s in [
            dates,
            missing,
            dates[::-3],
            dates - pd.Timedelta(days=365 * 80),
            dates.dt.tz_localize("UTC"),
            dates[:50].astype("object"),
        ]:
            pd.testing.assert_series_equal(utils.json_timestamps(s), by_element(s))
    time.tzset()


@pytest.mark.unit
@pytest.mark.parametrize("inplace", [False, True])
@pytest.mark.parametrize(
    "series,columns",
    [
        (pd.Series([1, 2], name="a"), ["a"]),
        (pd.Series([1, 2]), ["0"]),
        (pd.Series([1, 2], name="a", index=[5, 6]), ["index", "a"]),
    ],
)
def test_format_data_series(series, columns, inplace):
    result, _ = utils.format_data(series.copy(), inplace=inplace)
    assert list(result.columns) == columns


@pytest.mark.unit
def test_dict_merge_does_not_alias_an_input():
    source = {"a": 1}
    for result in (
        utils.dict_merge(source, None),
        utils.dict_merge({}, source),
        utils.dict_merge(None, None, source, {}),
    ):
        result["a"] = 2
        assert source == {"a": 1}
    assert utils.dict_merge(None, source, {"a": 3}, {"b": 4}) == {"a": 3, "b": 4}
