import dtale.global_state as global_state
from dtale.pandas_util import check_pandas_version

from dtale.utils import make_list, triple_quote
from dtale.query import build_query

CHART_EXPORT_CODE = (
    "\n# If you're having trouble viewing your chart in your notebook try passing your 'chart' into this snippet:\n"
    "#\n"
    "# from plotly.offline import iplot, init_notebook_mode\n"
    "#\n"
    "# init_notebook_mode(connected=True)\n"
    "# chart.pop('id', None) # for some reason iplot does not like 'id'\n"
    "# iplot(chart)"
)

CHARTS_EXPORT_CODE = (
    "\n# If you're having trouble viewing your chart in your notebook try passing your 'chart' into this snippet:\n"
    "#\n"
    "# from plotly.offline import iplot, init_notebook_mode\n"
    "#\n"
    "# init_notebook_mode(connected=True)\n"
    "# for chart in charts:\n"
    "#     chart.pop('id', None) # for some reason iplot does not like 'id'\n"
    "# iplot(figure)"
)


def build_final_chart_code(code):
    is_charts = (
        next(
            (
                c
                for c in make_list(code)
                if c.startswith("figure = go.Figure(data=charts,")
            ),
            None,
        )
        is not None
    )
    return "\n".join(
        make_list(code) + [CHARTS_EXPORT_CODE if is_charts else CHART_EXPORT_CODE]
    )


def _index_code(drop_index):
    """
    Code which does the same to the index of a dataframe as :meth:`dtale.utils.format_data`.

    :param drop_index: whether the data was loaded with `drop_index=True`
    :type drop_index: bool
    :return: lines of python code
    :rtype: str
    """
    return (
        "# remove any pre-existing indices for ease of use in the D-Tale code, but this is not required\n"
        "if isinstance(df, pd.Series):\n"
        "\tdf = df.to_frame()\n"
        "if not df.index.equals(pd.RangeIndex(0, len(df))):\n"
        "\tdf = df.reset_index({drop})\n"
        "elif df.index.name:\n"
        "\tdf = df.reset_index({drop}).drop('index', axis=1, errors='ignore')\n"
        "elif list(df.columns).count('index') == 1 and df['index'].tolist() == list(range(len(df))):\n"
        "\tdf = df.drop('index', axis=1)\n"
    ).format(drop="drop=True" if drop_index else "")


def period_code(has_periods):
    """
    Code which converts periods to timestamps, as :meth:`dtale.utils.format_data` does.

    :param has_periods: whether the data which was loaded held periods
    :type has_periods: bool
    """
    if not has_periods:
        return ""
    return (
        "# convert periods to timestamps\n"
        "for col in df.columns:\n"
        "\tdtype = str(df[col].dtype)\n"
        "\tif dtype == 'object':  # older versions of pandas can't infer the type of a period column\n"
        "\t\tdtype = pd.api.types.infer_dtype(df[col], skipna=True)\n"
        "\tif dtype.startswith('period') and df[col].notnull().any():\n"
        "\t\tdf[col] = df[col].apply(lambda x: x.to_timestamp() if pd.notnull(x) else pd.NaT)\n"
    )


def timezone_code(has_timezones):
    """
    Code which removes timezones, as :meth:`dtale.utils.format_data` does.

    :param has_timezones: whether the data which was loaded had timezones
    :type has_timezones: bool
    """
    if not has_timezones:
        return ""
    return (
        "# remove timezone information\n"
        "for col in df.columns:\n"
        "\tif getattr(df[col].dtype, 'tz', None) is not None and df[col].notnull().any():\n"
        "\t\tdf[col] = df[col].dt.tz_localize(None)\n"
    )


# the conversions of column values done while loading data & the settings recording that they were needed
CONVERSIONS = [("has_periods", period_code), ("has_timezones", timezone_code)]


def conversion_settings(settings):
    """The settings which have to be kept for data derived from data with these settings."""
    return {key: (settings or {}).get(key) for key, _ in CONVERSIONS}


def conversion_code(settings, existing_code=""):
    """
    :param settings: settings of the data
    :type settings: dict
    :param existing_code: code which already runs, conversions which are part of it are left out
    :type existing_code: str, optional
    :return: code for the conversions needed by the data
    :rtype: str
    """
    return "".join(
        code((settings or {}).get(key))
        for key, code in CONVERSIONS
        if code(True) not in existing_code
    )


def build_code_export(data_id, imports="import pandas as pd\n\n", query=None):
    """
    Helper function for building a string representing the code that was run to get the data you are viewing to that
    point.

    :param data_id: integer string identifier for a D-Tale process's data
    :type data_id: str
    :param imports: string representing the imports at the top of the code string
    :type imports: string, optional
    :param query: pandas dataframe query string
    :type query: str, optional
    :return: python code string
    """
    history = global_state.get_history(data_id) or []
    settings = global_state.get_settings(data_id) or {}
    ctxt_vars = global_state.get_context_variables(data_id)

    startup_code = settings.get("startup_code") or ""
    if startup_code and not startup_code.endswith("\n"):
        startup_code += "\n"
    xarray_setup = ""
    if global_state.get_dataset(data_id) is not None:
        xarray_dims = global_state.get_dataset_dim(data_id)
        if len(xarray_dims):
            xarray_setup = (
                "df = ds.sel({selectors}).to_dataframe()\n"
                "df = df.reset_index().drop('index', axis=1, errors='ignore')\n"
                "df = df.set_index(list(ds.dims.keys()))\n"
            ).format(
                selectors=", ".join(
                    "{}='{}'".format(k, v) for k, v in xarray_dims.items()
                )
            )
        else:
            xarray_setup = (
                "df = ds.to_dataframe()\n"
                "df = df.reset_index().drop('index', axis=1, errors='ignore')\n"
                "df = df.set_index(list(ds.dims.keys()))\n"
            )
    startup_str = (
        "# DISCLAIMER: 'df' refers to the data you passed in when calling 'dtale.show'\n\n"
        "{imports}"
        "{xarray_setup}"
        "{startup}"
        "if isinstance(df, (pd.DatetimeIndex, pd.MultiIndex)):\n"
        "\tdf = df.to_frame(index=False)\n\n"
        "{index_code}"
        "df.columns = [str(c) for c in df.columns]  # update columns to strings in case they are numbers\n"
        "{conversion_code}"
    ).format(
        imports=imports,
        xarray_setup=xarray_setup,
        startup=startup_code,
        index_code=_index_code(settings.get("drop_index")),
        # the code which derived this data may already have converted them
        conversion_code=conversion_code(settings, startup_code),
    )
    final_history = [startup_str] + history
    final_query = query
    if final_query is None:
        final_query = build_query(data_id, global_state.get_query(data_id))

    if final_query is not None and final_query != "":
        if not check_pandas_version("0.25.0"):
            # DataFrame.query does not support backticks, see run_query
            final_query = final_query.replace("`", "")
        if len(ctxt_vars or {}):
            final_history.append(
                (
                    "\n# this is injecting any context variables you may have passed into 'dtale.show'\n"
                    "import dtale.global_state as dtale_global_state\n"
                    "\n# DISCLAIMER: running this line in a different process than the one it originated will produce\n"
                    "#             differing results\n"
                    "ctxt_vars = dtale_global_state.get_context_variables('{data_id}')\n\n"
                    "df = df.query({query}, local_dict=ctxt_vars)\n"
                ).format(query=triple_quote(final_query), data_id=data_id)
            )
        else:
            final_history.append(
                "df = df.query({})\n".format(triple_quote(final_query))
            )
    elif global_state.get_query(data_id):
        final_history.append(
            "df = df.query({})\n".format(triple_quote(global_state.get_query(data_id)))
        )
    if "sortInfo" in settings:
        cols, dirs = [], []
        for col, dir in settings["sortInfo"]:
            cols.append(col)
            dirs.append("True" if dir == "ASC" else "False")
        final_history.append(
            "df = df.sort_values(['{cols}'], ascending=[{dirs}])\n".format(
                cols="', '".join(cols), dirs=", ".join(dirs)
            )
        )
    return final_history
