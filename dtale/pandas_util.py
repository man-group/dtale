import pandas as pd

from logging import getLogger

from dtale.utils import parse_version

logger = getLogger(__name__)


def check_pandas_version(version_number):
    return parse_version(pd.__version__) >= parse_version(version_number)


def has_dropna():
    return check_pandas_version("1.1.0")


def groupby(df, index, dropna=True):
    if has_dropna():
        return df.groupby(index, dropna=dropna)
    return df.groupby(index)


def groupby_code(index, dropna=True):
    if has_dropna():
        return ".groupby(['{index}'], dropna={dropna})".format(
            index="','".join(index), dropna=dropna
        )
    return ".groupby(['{index}'])".format(index="','".join(index))


def is_pandas2():
    return check_pandas_version("2.0.0")


def is_pandas3():
    return check_pandas_version("3.0.0")


MAD_CODE = "lambda s: (s - s.mean()).abs().mean()"


def mad(s):
    """Mean absolute deviation, pandas 2 removed its own version"""
    return (s - s.mean()).abs().mean()


def agg_func(agg):
    """Returns what to pass to :code:`agg` or :code:`transform` for the name of an aggregation"""
    return mad if agg == "mad" and is_pandas2() else agg


def agg_func_code(agg):
    return MAD_CODE if agg == "mad" and is_pandas2() else repr(agg)


def run_agg(obj, agg):
    """Runs an aggregation on a dataframe or on the output of :code:`groupby` or :code:`resample`"""
    # groups in older versions of pandas can't run "mad" if there's a column with that name
    columns = getattr(getattr(obj, "obj", obj), "columns", [])
    if agg == "mad" and (is_pandas2() or "mad" in columns or not hasattr(obj, "mad")):
        return mad(obj) if isinstance(obj, pd.Series) else obj.agg(mad)
    return getattr(obj, agg)()


def run_agg_code(agg):
    """Code for :meth:`dtale.pandas_util.run_agg`, to be added after the object"""
    # the formula in every version, older pandas can't run "mad" if a column has that name
    if agg == "mad":
        return ".agg({})".format(MAD_CODE)
    return ".{}()".format(agg)


def run_function(obj, calc_name):
    try:
        if hasattr(obj, calc_name):
            return getattr(obj, calc_name)()
    except BaseException as ex:
        logger.debug("Could not execute {} function: {}".format(calc_name, ex))
    return None


def assign_col_data(df, col, updates):
    if is_pandas2():
        df[col] = updates
    else:
        df.loc[:, col] = updates
