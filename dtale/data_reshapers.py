import pandas as pd

from scipy import stats

import dtale.global_state as global_state
import dtale.pandas_util as pandas_util
from dtale.query import run_query
from dtale.utils import make_list, normalize_freq


def flatten_columns(df, columns=None):
    if columns is not None:
        return [
            " ".join(
                [
                    "{}-{}".format(c1, str(c2))
                    for c1, c2 in zip(make_list(columns), make_list(col_val))
                ]
            ).strip()
            for col_val in df.columns.values
        ]
    return [
        " ".join([str(c) for c in make_list(col)]).strip() for col in df.columns.values
    ]


def flatten_columns_code(columns=None):
    """Code which does the same to `df.columns` as :meth:`flatten_columns`."""
    values = "(col if isinstance(col, (list, tuple)) else [col])"
    if columns is not None:
        parts = "['{{}}-{{}}'.format(c1, str(c2)) for c1, c2 in zip({!r}, {})]".format(
            make_list(columns), values
        )
    else:
        parts = "[str(c) for c in {}]".format(values)
    return "df.columns = [' '.join({}).strip() for col in df.columns.values]".format(
        parts
    )


class DataReshaper(object):
    def __init__(self, data_id, shape_type, cfg):
        self.data_id = data_id
        if shape_type == "pivot":
            self.builder = PivotBuilder(cfg)
        elif shape_type == "aggregate":
            self.builder = AggregateBuilder(cfg)
        elif shape_type == "transpose":
            self.builder = TransposeBuilder(cfg)
        elif shape_type == "resample":
            self.builder = ResampleBuilder(cfg)
        else:
            raise NotImplementedError(
                "{} data re-shaper not implemented yet!".format(shape_type)
            )

    def reshape(self):
        data = run_query(
            global_state.get_data(self.data_id),
            global_state.get_query(self.data_id),
            global_state.get_context_variables(self.data_id),
        )
        return self.builder.reshape(data)

    def build_code(self):
        return self.builder.build_code()


class PivotBuilder(object):
    def __init__(self, cfg):
        self.cfg = cfg

    def reshape(self, data):
        index, columns, values, aggfunc = (
            self.cfg.get(p) for p in ["index", "columns", "values", "aggfunc"]
        )
        # leave out a missing aggfunc so that pandas uses its default, the mean
        kwargs = {} if aggfunc is None else dict(aggfunc=pandas_util.agg_func(aggfunc))
        pivot_data = pd.pivot_table(
            data, values=values, index=index, columns=columns, **kwargs
        )
        if len(values) == 1:
            pivot_data.columns = pivot_data.columns.droplevel(0)
        if self.cfg.get("columnNameHeaders", False):
            pivot_data.columns = flatten_columns(pivot_data, columns=columns)
        else:
            pivot_data.columns = flatten_columns(pivot_data)
        pivot_data = pivot_data.rename_axis(None, axis=1)
        return pivot_data

    def build_code(self):
        index, columns, values, aggfunc = (
            self.cfg.get(p) for p in ["index", "columns", "values", "aggfunc"]
        )
        aggfunc_param = (
            ""
            if aggfunc is None
            else ", aggfunc={}".format(pandas_util.agg_func_code(aggfunc))
        )
        code = [
            "df = pd.pivot_table(df, values={!r}, index={!r}, columns={!r}{})".format(
                values, index, columns, aggfunc_param
            )
        ]
        if len(values) == 1:
            code.append("df.columns = df.columns.droplevel(0)")
        headers = columns if self.cfg.get("columnNameHeaders", False) else None
        code.append(flatten_columns_code(headers))
        code.append("df = df.rename_axis(None, axis=1)")
        return "\n".join(code)


def str_joiner(vals, join_char="|"):
    return join_char.join(vals)


def custom_agg_handler(agg):
    if agg == "gmean":
        return stats.gmean
    if agg == "str_joiner":
        return str_joiner
    return pandas_util.agg_func(agg)


def custom_aggregate_handler(cols):
    return {
        col: [custom_agg_handler(agg) for agg in aggs] for col, aggs in cols.items()
    }


def custom_agg_code(cols):
    """Code for the dictionary passed to `aggregate`, matching :meth:`custom_aggregate_handler`."""
    return ",\n".join(
        "\t{!r}: [{}]".format(
            col,
            ", ".join(
                (
                    agg
                    if agg in ["gmean", "str_joiner"]
                    or pandas_util.agg_func(agg) is pandas_util.mad
                    else repr(agg)
                )
                for agg in aggs
            ),
        )
        for col, aggs in cols.items()
    )


class AggregateBuilder(object):
    def __init__(self, cfg):
        self.cfg = cfg

    def reshape(self, data):
        index, agg, dropna = (self.cfg.get(p) for p in ["index", "agg", "dropna"])
        agg_type, func, cols = (agg.get(p) for p in ["type", "func", "cols"])

        if index:
            agg_data = pandas_util.groupby(
                data, index, dropna=dropna if dropna is not None else True
            )
            if agg_type == "func":
                if "count_pct" == func:
                    counts = agg_data.size()
                    return pd.DataFrame(
                        {"Count": counts, "Percentage": (counts / len(data)) * 100}
                    )
                if cols:
                    agg_data = agg_data[cols]
                elif pandas_util.is_pandas2():
                    non_str_cols = [
                        c
                        for c in data.select_dtypes(exclude="object").columns
                        if hasattr(agg_data, c) and c != index
                    ]
                    agg_data = agg_data[non_str_cols]

                return (
                    agg_data.agg(stats.gmean)
                    if func == "gmean"
                    else pandas_util.run_agg(agg_data, func)
                )
            agg_data = agg_data.aggregate(custom_aggregate_handler(cols))
            agg_data.columns = flatten_columns(agg_data)
            return agg_data

        agg_data = data[list(cols)] if cols else data
        if agg_type == "func":
            agg_data = (
                agg_data.apply(stats.gmean)
                if func == "gmean"
                else pandas_util.run_agg(agg_data, func)
            )
            return agg_data.to_frame().T

        # one row for each aggregation
        return agg_data.aggregate(custom_aggregate_handler(cols))

    def build_code(self):
        index, agg, dropna = (self.cfg.get(p) for p in ["index", "agg", "dropna"])
        dropna = dropna if dropna is not None else True
        agg_type, func, cols = (agg.get(p) for p in ["type", "func", "cols"])
        aggs = [func] if agg_type == "func" else sum(map(make_list, cols.values()), [])
        code = []
        if "gmean" in aggs:
            code.append("from scipy.stats import gmean")
        if "str_joiner" in aggs:
            code.append("\ndef str_joiner(vals):\n\treturn '|'.join(vals)\n")
        if agg_type != "func" and pandas_util.mad in map(pandas_util.agg_func, aggs):
            # a named function, so that the names of the columns match
            code.append("\ndef mad(s):\n\treturn (s - s.mean()).abs().mean()\n")
        func_code = ".agg(gmean)" if func == "gmean" else pandas_util.run_agg_code(func)

        if index:
            dropna_param = (
                ", dropna={}".format(dropna) if pandas_util.has_dropna() else ""
            )
            groupby = ".groupby({!r}{})".format(make_list(index), dropna_param)
            if agg_type == "func":
                if func == "count_pct":
                    code += [
                        "total_records = len(df)",
                        "counts = df{}.size()".format(groupby),
                        "df = pd.DataFrame({'Count': counts, 'Percentage': (counts / total_records) * 100})",
                    ]
                    return "\n".join(code)
                selection = ""
                if cols:
                    selection = "[{!r}]".format(cols)
                elif pandas_util.is_pandas2():
                    selection = "[list(df.select_dtypes(exclude='object').columns)]"
                code.append("df = df{}{}{}".format(groupby, selection, func_code))
                return "\n".join(code)
            code += [
                "df = df{}.aggregate({{".format(groupby),
                custom_agg_code(cols),
                "})",
                flatten_columns_code(),
            ]
            return "\n".join(code)

        if cols:
            code.append("df = df[{!r}]".format(list(cols)))
        if agg_type == "func":
            if func == "gmean":
                func_code = ".apply(gmean)"
            code += ["df = df{}".format(func_code), "df = df.to_frame().T"]
        else:
            code += ["df = df.aggregate({", custom_agg_code(cols), "})"]
        return "\n".join(code)


class TransposeBuilder(object):
    def __init__(self, cfg):
        self.cfg = cfg

    def reshape(self, data):
        index, columns = (self.cfg.get(p) for p in ["index", "columns"])
        t_data = data.set_index(index)
        if any(t_data.index.duplicated()):
            raise Exception(
                "Transposed data contains duplicates, please specify additional index or filtering"
            )
        if columns is not None:
            t_data = t_data[columns]
        t_data = t_data.T
        if len(index) > 1:
            t_data.columns = flatten_columns(t_data)
        t_data = t_data.rename_axis(None, axis=1)
        return t_data

    def build_code(self):
        index, columns = (self.cfg.get(p) for p in ["index", "columns"])
        selection = "" if columns is None else "[{!r}]".format(columns)
        code = ["df = df.set_index({!r}){}.T".format(index, selection)]
        if len(index) > 1:
            code.append(flatten_columns_code())
        code.append("df = df.rename_axis(None, axis=1)")
        return "\n".join(code)


class ResampleBuilder(object):
    def __init__(self, cfg):
        self.cfg = cfg

    def reshape(self, data):
        index, columns, freq, agg = (
            self.cfg.get(p) for p in ["index", "columns", "freq", "agg"]
        )
        t_data = data.set_index(index)
        if columns is not None:
            t_data = t_data[columns]
        t_data = pandas_util.run_agg(t_data.resample(normalize_freq(freq)), agg)
        if not columns or len(columns) > 1:
            t_data.columns = flatten_columns(t_data)
        t_data.index.name = "{}_{}".format(index, freq)
        t_data = t_data.reset_index()
        return t_data

    def build_code(self):
        index, columns, freq, agg = (
            self.cfg.get(p) for p in ["index", "columns", "freq", "agg"]
        )
        code = ["df = df.set_index({!r})".format(index)]
        if columns is not None:
            code.append("df = df[{!r}]".format(columns))
        # resampled data has never had its own version of "mad"
        agg_code = (
            ".agg({})".format(pandas_util.MAD_CODE)
            if agg == "mad"
            else pandas_util.run_agg_code(agg)
        )
        code.append("df = df.resample({!r}){}".format(normalize_freq(freq), agg_code))
        if not columns or len(columns) > 1:
            code.append(flatten_columns_code())
        code.append("df.index.name = {!r}".format("{}_{}".format(index, freq)))
        code.append("df = df.reset_index()")
        return "\n".join(code)
