# coding=utf-8
import random
import six
import string
import time
import unicodedata
from decimal import Decimal

import numpy as np
import pandas as pd
from scipy.stats import mstats
from strsimpy.damerau import Damerau
from strsimpy.jaccard import Jaccard
from strsimpy.jaro_winkler import JaroWinkler
from strsimpy.levenshtein import Levenshtein
from strsimpy.normalized_levenshtein import NormalizedLevenshtein

import dtale.global_state as global_state
import dtale.pandas_util as pandas_util
from dtale.translations import text
from dtale.utils import classify_type, apply, make_list


class ColumnBuilder(object):
    def __init__(self, data_id, column_type, name, cfg):
        self.data_id = data_id
        if column_type == "numeric":
            self.builder = NumericColumnBuilder(name, cfg)
        elif column_type == "string":
            self.builder = StringColumnBuilder(name, cfg)
        elif column_type == "concatenate":
            self.builder = ConcatenateColumnBuilder(name, cfg)
        elif column_type == "replace":
            self.builder = ReplaceColumnBuilder(name, cfg)
        elif column_type == "datetime":
            self.builder = DatetimeColumnBuilder(name, cfg)
        elif column_type == "bins":
            self.builder = BinsColumnBuilder(name, cfg)
        elif column_type == "random":
            self.builder = RandomColumnBuilder(name, cfg)
        elif column_type == "type_conversion":
            self.builder = TypeConversionColumnBuilder(name, cfg)
        elif column_type == "transform":
            self.builder = TransformColumnBuilder(name, cfg)
        elif column_type == "winsorize":
            self.builder = WinsorizeColumnBuilder(name, cfg)
        elif column_type == "zscore_normalize":
            self.builder = ZScoreNormalizeColumnBuilder(name, cfg)
        elif column_type == "similarity":
            self.builder = SimilarityColumnBuilder(name, cfg)
        elif column_type == "standardize":
            self.builder = StandardizedColumnBuilder(name, cfg)
        elif column_type == "encoder":
            self.builder = EncoderColumnBuilder(name, cfg)
        elif column_type == "cleaning":
            self.builder = CleaningColumnBuilder(name, cfg)
        elif column_type == "diff":
            self.builder = DiffColumnBuilder(name, cfg)
        elif column_type == "data_slope":
            self.builder = TimeseriesDataSlopeBuilder(name, cfg)
        elif column_type == "rolling":
            self.builder = RollingBuilder(name, cfg)
        elif column_type == "exponential_smoothing":
            self.builder = ExponentialSmoothingBuilder(name, cfg)
        elif column_type == "cumsum":
            self.builder = CumsumColumnBuilder(name, cfg)
        elif column_type == "shift":
            self.builder = ShiftBuilder(name, cfg)
        elif column_type == "expanding":
            self.builder = ExpandingBuilder(name, cfg)
        elif column_type == "substring":
            self.builder = SubstringBuilder(name, cfg)
        elif column_type == "split":
            self.builder = SplitBuilder(name, cfg)
        else:
            raise NotImplementedError(
                "'{}' column builder not implemented yet!".format(column_type)
            )

    def build_column(self):
        data = global_state.get_data(self.data_id)
        return self.builder.build_column(data)

    def build_code(self):
        return self.builder.build_code()


class NumericColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        left, right, operation = (
            self.cfg.get(p) for p in ["left", "right", "operation"]
        )
        left = data[left["col"]] if "col" in left else float(left["val"])
        right = data[right["col"]] if "col" in right else float(right["val"])
        if operation == "sum":
            return left + right
        if operation == "difference":
            return left - right
        if operation == "multiply":
            return left * right
        if operation == "divide":
            return left / right
        return np.nan

    def build_code(self):
        left, right, operation = (
            self.cfg.get(p) for p in ["left", "right", "operation"]
        )
        operations = dict(sum="+", difference="-", multiply="*", divide="/")
        return "df.loc[:, '{name}'] = {left} {operation} {right}".format(
            name=self.name,
            operation=operations.get(operation),
            left="df['{}']".format(left["col"]) if "col" in left else left["val"],
            right="df['{}']".format(right["col"]) if "col" in right else right["val"],
        )


class StringColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        cols, join_char = (self.cfg.get(p) for p in ["cols", "joinChar"])
        return pd.Series(
            # pandas 3 leaves missing values as NaN here, where older versions made them the text "nan"
            data[cols].astype("str").fillna("nan").agg(join_char.join, axis=1),
            index=data.index,
            name=self.name,
        )

    def build_code(self):
        cols, join_char = (self.cfg.get(p) for p in ["cols", "joinChar"])
        data_str = "df[['{cols}']].astype('str').fillna('nan').agg({join_char}.join, axis=1)".format(
            cols="', '".join(cols), join_char=repr(join_char)
        )
        return (
            "df.loc[:, '{name}'] = pd.Series({data_str}, index=df.index, name='{name}')"
        ).format(name=self.name, data_str=data_str)


class ConcatenateColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        left, right = (self.cfg.get(p) for p in ["left", "right"])
        left = data[left["col"]].astype("str") if "col" in left else left["val"]
        right = data[right["col"]].astype("str") if "col" in right else right["val"]
        return left + right

    def build_code(self):
        left, right = (self.cfg.get(p) for p in ["left", "right"])
        return "df.loc[:, '{name}'] = {left} + {right}".format(
            name=self.name,
            left=(
                "df['{}'].astype('str')".format(left["col"])
                if "col" in left
                else repr(left["val"])
            ),
            right=(
                "df['{}'].astype('str')".format(right["col"])
                if "col" in right
                else repr(right["val"])
            ),
        )


class ReplaceColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, search, replacement, case, regex = (
            self.cfg.get(p)
            for p in ["col", "search", "replacement", "caseSensitive", "regex"]
        )
        kwargs = dict(case=case)
        if pandas_util.check_pandas_version("0.23.0"):
            kwargs["regex"] = regex
        return pd.Series(
            data[col].str.replace(search, replacement, **kwargs),
            index=data.index,
            name=self.name,
        )

    def build_code(self):
        return "df.loc[:, '{name}'] = {code}".format(
            name=self.name, code=self.build_replace_code()
        )

    def build_replace_code(self):
        col, search, replacement, case, regex = (
            self.cfg.get(p)
            for p in ["col", "search", "replacement", "caseSensitive", "regex"]
        )
        kwargs = ""
        if pandas_util.check_pandas_version("0.23.0"):
            kwargs = ", regex={}".format("True" if regex else "False")
        return "df['{col}'].str.replace({search}, {replacement}, case={case}{kwargs})".format(
            col=col,
            search=repr(search),
            replacement=repr(replacement),
            case="True" if case else "False",
            kwargs=kwargs,
        )


FREQ_MAPPING = dict(month="M", quarter="Q", year="Y")


class DatetimeColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col = self.cfg["col"]
        if "timeDifference" in self.cfg:
            if self.cfg["timeDifference"] == "now":
                return pd.Series(
                    pd.Timestamp("now") - data[col], index=data.index, name=self.name
                )
            return pd.Series(
                data[col] - data[self.cfg["timeDifferenceCol"]],
                index=data.index,
                name=self.name,
            )
        if "property" in self.cfg:
            if self.cfg["property"] == "weekday_name":
                return data[col].dt.day_name()
            return getattr(data[col].dt, self.cfg["property"])
        conversion_key = self.cfg["conversion"]
        [freq, how] = conversion_key.split("_")
        freq = FREQ_MAPPING[freq]
        conversion_data = (
            data[[col]]
            .set_index(col)
            .index.to_period(freq)
            .to_timestamp(how=how)
            .normalize()
        )
        return pd.Series(conversion_data, index=data.index, name=self.name)

    def build_code(self):
        if "timeDifference" in self.cfg:
            if self.cfg["timeDifference"] == "now":
                return "df.loc[:, '{name}'] = pd.Timestamp('now') - df['{col}']".format(
                    name=self.name, **self.cfg
                )
            return (
                "df.loc[:, '{name}'] = df['{col}'] - df['{timeDifferenceCol}']".format(
                    name=self.name, **self.cfg
                )
            )
        if "property" in self.cfg:
            if self.cfg["property"] == "weekday_name":
                return "df.loc[:, '{name}'] = df['{col}'].dt.day_name()".format(
                    name=self.name, **self.cfg
                )
            return "df.loc[:, '{name}'] = df['{col}'].dt.{property}".format(
                name=self.name, **self.cfg
            )
        conversion_key = self.cfg["conversion"]
        [freq, how] = conversion_key.split("_")
        freq = FREQ_MAPPING[freq]
        return (
            "period_data = df[['{col}']].set_index('{col}').index.to_period('{freq}')"
            ".to_timestamp(how='{how}').normalize()\n"
            "df.loc[:, '{name}'] = pd.Series(period_data, index=df.index, name='{name}')"
        ).format(name=self.name, col=self.cfg["col"], freq=freq, how=how)


class BinsColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, operation, bins, labels = (
            self.cfg.get(p) for p in ["col", "operation", "bins", "labels"]
        )
        bins = int(bins)
        if operation == "cut":
            bin_data = pd.cut(data[col], bins=bins)
        else:
            bin_data = pd.qcut(data[col], q=bins)
        if labels:
            cats = {idx: str(cat) for idx, cat in enumerate(labels.split(","))}
        else:
            cats = {idx: str(cat) for idx, cat in enumerate(bin_data.cat.categories)}
        return pd.Series(bin_data.cat.codes.map(cats), index=data.index, name=self.name)

    def build_test(self, data):
        col, operation, bins, labels = (
            self.cfg.get(p) for p in ["col", "operation", "bins", "labels"]
        )
        bins = int(bins)
        if operation == "cut":
            bin_data = pd.cut(data[col], bins=bins)
        else:
            bin_data = pd.qcut(data[col], q=bins)
        # one count per bin, also for empty bins, and without the missing values (code -1)
        counts = bin_data.cat.codes.value_counts()
        counts = [
            int(counts.get(code, 0)) for code in range(len(bin_data.cat.categories))
        ]
        if labels:
            labels = labels.split(",")
        else:
            labels = list(map(str, bin_data.cat.categories))
        return counts, labels

    def build_code(self):
        col, operation, bins, labels = (
            self.cfg.get(p) for p in ["col", "operation", "bins", "labels"]
        )
        bins_code = []
        if operation == "cut":
            bins_code.append(
                "bin_data = pd.cut(df['{col}'], bins={bins})".format(col=col, bins=bins)
            )
        else:
            bins_code.append(
                "bin_data = pd.qcut(df['{col}'], q={bins})".format(col=col, bins=bins)
            )
        if labels:
            labels_str = ", ".join(
                [
                    "{}: {}".format(idx, repr(cat))
                    for idx, cat in enumerate(labels.split(","))
                ]
            )
            labels_str = "{" + labels_str + "}"
            bins_code.append("bin_cats = {labels}".format(labels=labels_str))
        else:
            bins_code.append(
                "bin_cats = {idx: str(cat) for idx, cat in enumerate(bin_data.cat.categories)}"
            )
        s_str = "df.loc[:, '{name}'] = pd.Series(bin_data.cat.codes.map(bin_cats), index=df.index, name='{name}')"
        bins_code.append(s_str.format(name=self.name))
        return "\n".join(bins_code)


def id_generator(size=10, chars=string.ascii_uppercase + string.digits):
    return "".join(random.choice(chars) for _ in range(int(size)))


class RandomColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        rand_type = self.cfg["type"]
        if "string" == rand_type:
            kwargs = dict(size=self.cfg.get("length", 10))
            if self.cfg.get("chars"):
                kwargs["chars"] = self.cfg["chars"]
            return pd.Series(
                [id_generator(**kwargs) for _ in range(len(data))],
                index=data.index,
                name=self.name,
            )
        if "int" == rand_type:
            low = self.cfg.get("low", 0)
            high = self.cfg.get("high", 100)
            return pd.Series(
                np.random.randint(low, high=high, size=len(data)),
                index=data.index,
                name=self.name,
            )
        if "date" == rand_type:
            start = pd.Timestamp(self.cfg.get("start") or "19000101")
            end = pd.Timestamp(self.cfg.get("end") or "21991231")
            business_days = self.cfg.get("businessDay") is True
            timestamps = self.cfg.get("timestamps") is True
            if timestamps:

                def pp(start, end, n):
                    start_u = start.value // 10**9
                    end_u = end.value // 10**9
                    return pd.DatetimeIndex(
                        (10**9 * np.random.randint(start_u, end_u, n)).view("M8[ns]")
                    )

                dates = pp(pd.Timestamp(start), pd.Timestamp(end), len(data))
            else:
                dates = pd.date_range(start, end, freq="B" if business_days else "D")
                dates = [
                    dates[i]
                    for i in np.random.randint(0, len(dates) - 1, size=len(data))
                ]
            return pd.Series(dates, index=data.index, name=self.name)
        if "bool" == rand_type:
            return pd.Series(
                np.random.choice([True, False], len(data)),
                index=data.index,
                name=self.name,
            )
        if "choice" == rand_type:
            choices = (
                self.cfg.get("choices")
                or "a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z"
            )
            choices = choices.split(",")
            return pd.Series(
                np.random.choice(choices, len(data)), index=data.index, name=self.name
            )

        # floats
        low = float(self.cfg.get("low", 0))
        high = float(self.cfg.get("high", 1))
        return pd.Series(
            np.random.uniform(low, high, len(data)), index=data.index, name=self.name
        )

    def build_code(self):
        rand_type = self.cfg["type"]
        if "string" == rand_type:
            kwargs = []
            if self.cfg.get("length", 10) != 10:
                kwargs.append("size={size}".format(size=int(self.cfg["length"])))
            if self.cfg.get("chars"):
                kwargs.append("chars={}".format(repr(self.cfg["chars"])))
            kwargs = ", ".join(kwargs)
            return (
                "\nimport random\nimport string\n\n"
                "def id_generator(size=10, chars=string.ascii_uppercase + string.digits):\n"
                "\treturn ''.join(random.choice(chars) for _ in range(size))\n\n"
                "df.loc[:, '{name}'] = pd.Series([id_generator({kwargs}) for _ in range(len(df))], index=df.index)"
            ).format(kwargs=kwargs, name=self.name)

        if "bool" == rand_type:
            return (
                "\nimport numpy as np\n\n"
                "df.loc[:, '{name}'] = pd.Series(np.random.choice([True, False], len(df)), index=df.index)"
            ).format(name=self.name)
        if "date" == rand_type:
            start = pd.Timestamp(self.cfg.get("start") or "19000101")
            end = pd.Timestamp(self.cfg.get("end") or "21991231")
            business_days = self.cfg.get("businessDay") is True
            timestamps = self.cfg.get("timestamps") is True
            if timestamps:
                code = (
                    "\nimport numpy as np\n\n"
                    "def pp(start, end, n):\n"
                    "\tstart_u = start.value // 10 ** 9\n"
                    "\tend_u = end.value // 10 ** 9\n"
                    "\treturn pd.DatetimeIndex(\n"
                    "\t\t(10 ** 9 * np.random.randint(start_u, end_u, n, dtype=np.int64)).view('M8[ns]')\n"
                    "\t)\n\n"
                    "df.loc[:, '{name}'] = pd.Series(\n"
                    "\tpp(pd.Timestamp('{start}'), pd.Timestamp('{end}'), len(df)), index=df.index\n"
                    ")"
                ).format(
                    name=self.name,
                    start=start.strftime("%Y%m%d"),
                    end=end.strftime("%Y%m%d"),
                )
            else:
                freq = ", freq='B'" if business_days else ""
                code = (
                    "\nimport numpy as np\n\n"
                    "dates = pd.date_range('{start}', '{end}'{freq})\n"
                    "dates = [dates[i] for i in np.random.randint(0, len(dates) - 1, size=len(df))]\n"
                    "df.loc[:, '{name}'] = pd.Series(dates, index=df.index)"
                ).format(
                    name=self.name,
                    start=start.strftime("%Y%m%d"),
                    end=end.strftime("%Y%m%d"),
                    freq=freq,
                )
            return code
        if "choice" == rand_type:
            choices = (
                self.cfg.get("choices")
                or "a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z"
            )
            return (
                "\nimport numpy as np\n\n"
                "df.loc[:, '{name}'] = pd.Series(np.random.choice({choices}, len(df)), index=df.index)"
            ).format(choices=repr(choices.split(",")), name=self.name)

        if "int" == rand_type:
            low = self.cfg.get("low", 0)
            high = self.cfg.get("high", 100)
            return (
                "\nimport numpy as np\n\n"
                "df.loc[:, '{name}'] = pd.Series(np.random.randint({low}, high={high}, size=len(df)), "
                "index=df.index)"
            ).format(name=self.name, low=low, high=high)

        low = self.cfg.get("low", 0)
        high = self.cfg.get("high", 1)
        return (
            "\nimport numpy as np\n\n"
            "df.loc[:, '{name}'] = pd.Series(np.random.uniform({low}, {high}, len(df)), index=df.index)"
        ).format(low=low, high=high, name=self.name)


def _decimal_text_to_int64(value):
    number = Decimal(str(value))
    if not number.is_finite() or not -(2**63) - 1 < number < 2**63:
        raise ValueError("Value does not fit in a signed 64-bit integer")
    return int(number)


class TypeConversionColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, from_type, to_type = (self.cfg.get(p) for p in ["col", "from", "to"])
        s = data[col]
        classifier = classify_type(from_type)
        if (
            classifier == "S"
        ):  # col can be (str or category) -> date, int, float, bool, category
            if to_type == "date":
                date_kwargs = {}
                if self.cfg.get("fmt"):
                    date_kwargs["format"] = self.cfg["fmt"]
                elif not pandas_util.is_pandas3():
                    date_kwargs["infer_datetime_format"] = True
                return pd.Series(
                    pd.to_datetime(s, **date_kwargs), name=self.name, index=s.index
                )
            elif to_type == "int":
                if s.str.startswith("0x").any():

                    def str_hex_to_int(v):
                        return v if pd.isnull(v) else int(v, base=16)

                    return pd.Series(
                        apply(s, str_hex_to_int), name=self.name, index=s.index
                    )
                return pd.Series(
                    s.map(_decimal_text_to_int64).astype("int64"),
                    name=self.name,
                    index=s.index,
                )
            elif to_type == "float":
                if s.str.startswith("0x").any():
                    return pd.Series(
                        apply(s, float.fromhex), name=self.name, index=s.index
                    )
                return pd.Series(
                    pd.to_numeric(s, errors="coerce"), name=self.name, index=s.index
                )
            else:
                if from_type.startswith("mixed"):
                    if to_type == "float":
                        return pd.Series(
                            pd.to_numeric(s, errors="coerce"),
                            name=self.name,
                            index=s.index,
                        )
                    elif to_type == "bool":

                        def _process_mixed_bool(v):
                            if isinstance(v, bool):
                                return v
                            if isinstance(v, six.string_types):
                                return dict(true=True, false=False).get(
                                    v.lower(), np.nan
                                )
                            return np.nan

                        return pd.Series(
                            apply(s, _process_mixed_bool), name=self.name, index=s.index
                        )
                return pd.Series(s.astype(to_type), name=self.name, index=s.index)
        elif classifier == "I":  # date, float, category, str, bool
            if to_type == "date":
                unit = self.cfg.get("unit") or "D"
                if unit == "YYYYMMDD":
                    return pd.Series(
                        apply(s.astype("str"), pd.Timestamp),
                        name=self.name,
                        index=s.index,
                    )
                return pd.Series(
                    pd.to_datetime(s, unit=unit), name=self.name, index=s.index
                )
            elif to_type == "hex":

                def int_to_hex(v):
                    return v if pd.isnull(v) else hex(v)

                return pd.Series(apply(s, int_to_hex), name=self.name, index=s.index)
            elif to_type == "bool":
                bool_cfg = self.cfg.get("cfg") or {}
                cond = None
                if bool_cfg.get("equals", {}).get("active", False):
                    cond = s.isin(
                        [int(v) for v in bool_cfg["equals"]["value"].split(",")]
                    )
                if bool_cfg.get("greaterThan", {}).get("active", False):
                    gt_cond = s > int(bool_cfg["greaterThan"]["value"])
                    cond = gt_cond if cond is None else cond | gt_cond
                if bool_cfg.get("lessThan", {}).get("active", False):
                    lt_cond = s < int(bool_cfg["lessThan"]["value"])
                    cond = lt_cond if cond is None else cond | lt_cond
                return pd.Series(
                    False if cond is None else cond, name=self.name, index=s.index
                )
            return pd.Series(s.astype(to_type), name=self.name, index=s.index)
        elif classifier == "F":  # str, int
            if to_type == "hex":
                return pd.Series(apply(s, float.hex), name=self.name, index=s.index)
            return pd.Series(s.astype(to_type), name=self.name, index=s.index)
        elif classifier == "D":  # str, int
            if to_type == "int":
                unit = self.cfg.get("unit")
                if unit == "YYYYMMDD":
                    return pd.Series(
                        s.dt.strftime("%Y%m%d").astype(int),
                        name=self.name,
                        index=s.index,
                    )
                if unit == "ms":
                    epoch = pd.Timestamp(0, tz="UTC").tz_convert(s.dt.tz)
                    return pd.Series(
                        (s - epoch) // pd.Timedelta(milliseconds=1),
                        name=self.name,
                        index=s.index,
                    )
                return pd.Series(
                    apply(s, lambda x: time.mktime(x.timetuple())).astype(int)
                )
            return pd.Series(
                s.dt.strftime(self.cfg.get("fmt") or "%Y%m%d"),
                name=self.name,
                index=s.index,
            )
        elif classifier == "B":
            return pd.Series(s.astype(to_type), name=self.name, index=s.index)
        raise NotImplementedError(
            "data type conversion not supported for dtype: {}".format(from_type)
        )

    def _wrap_code(self, code):
        return "df.loc[:, '{name}'] = {code}".format(name=self.name, code=code)

    def build_code(self):
        col, from_type, to_type = (self.cfg.get(p) for p in ["col", "from", "to"])
        s = "df['{col}']".format(col=col)
        classifier = classify_type(from_type)
        if classifier == "S":  # date, int, float, bool, category
            if to_type == "date":
                date_kwargs = ""
                if self.cfg.get("fmt"):
                    date_kwargs += ", format='{}'".format(self.cfg["fmt"])
                elif not pandas_util.is_pandas3():
                    date_kwargs += ", infer_datetime_format=True"
                code = "pd.Series(pd.to_datetime({s}{kwargs}), name='{name}', index={s}.index)"
                return self._wrap_code(
                    code.format(s=s, name=self.name, kwargs=date_kwargs)
                )
            elif to_type == "int":
                return (
                    "from decimal import Decimal\n\n"
                    "def _decimal_text_to_int64(value):\n"
                    "\tnumber = Decimal(str(value))\n"
                    "\tif not number.is_finite() or not -(2**63) - 1 < number < 2**63:\n"
                    "\t\traise ValueError('Value does not fit in a signed 64-bit integer')\n"
                    "\treturn int(number)\n\n"
                    "s = {s}\n"
                    "if s.str.startswith('0x').any():\n"
                    "\tdef str_hex_to_int(v):\n"
                    "\t\treturn v if pd.isnull(v) else int(v, base=16)\n"
                    "\tstr_data = s.apply(str_hex_to_int)\n"
                    "else:\n"
                    "\tstr_data = s.map(_decimal_text_to_int64).astype('int64')\n"
                    "df.loc[:, '{name}'] = pd.Series(str_data, name='{name}', index=s.index)"
                ).format(s=s, name=self.name)
            elif to_type == "float":
                return (
                    "s = {s}\n"
                    "if s.str.startswith('0x').any():\n"
                    "\tstr_data = s.apply(float.fromhex)\n"
                    "else:\n"
                    "\tstr_data = pd.to_numeric(s, errors='coerce')\n"
                    "df.loc[:, '{name}'] = pd.Series(str_data, name='{name}', index=s.index)"
                ).format(s=s, name=self.name)
            else:
                if from_type.startswith("mixed"):
                    if to_type == "float":
                        return self._wrap_code(
                            "pd.Series(pd.to_numeric({s}, errors='coerce'), name='{name}', index={s}.index)".format(
                                s=s, name=self.name
                            )
                        )
                    elif to_type == "bool":
                        return (
                            "\nimport numpy as np\nfrom six import string_types\n\n"
                            "def _process_mixed_bool(v):\n"
                            "\tif isinstance(v, bool):\n"
                            "\t\treturn v\n"
                            "\tif isinstance(v, string_types):\n"
                            "\t\treturn dict(true=True, false=False).get(v.lower(), np.nan)\n"
                            "\treturn np.nan\n\n"
                            "df.loc[:, '{name}'] = pd.Series(\n"
                            "\t{s}.apply(_process_mixed_bool), name='{name}', index={s}.index\n"
                            ")"
                        ).format(s=s, name=self.name)
                return self._wrap_code(
                    "pd.Series({s}.astype('{to_type}'), name='{name}', index={s}.index)".format(
                        s=s, to_type=to_type, name=self.name
                    )
                )
        elif classifier == "I":  # date, float, category, str, bool, hex
            if to_type == "date":
                unit = self.cfg.get("unit") or "D"
                if unit == "YYYYMMDD":
                    return self._wrap_code(
                        "pd.Series({s}.astype(str).apply(pd.Timestamp), name='{name}', index={s}.index)".format(
                            s=s, name=self.name
                        )
                    )
                return self._wrap_code(
                    "pd.Series(pd.to_datetime({s}, unit='{unit}'), name='{name}', index={s}.index)".format(
                        s=s, name=self.name, unit=unit
                    )
                )
            elif to_type == "hex":
                return self._wrap_code(
                    (
                        "pd.Series(\n"
                        "\t{s}.apply(lambda v: v if pd.isnull(v) else hex(v)), name='{name}', index={s}.index\n"
                        ")"
                    ).format(s=s, name=self.name)
                )
            elif to_type == "bool":
                bool_cfg = self.cfg.get("cfg") or {}
                conds = []
                if bool_cfg.get("equals", {}).get("active", False):
                    conds.append(
                        "cond"
                        + str(len(conds) + 1)
                        + " = {s}.isin(["
                        + bool_cfg["equals"]["value"]
                        + "])"
                    )
                if bool_cfg.get("greaterThan", {}).get("active", False):
                    conds.append(
                        "cond"
                        + str(len(conds) + 1)
                        + " = {s} > "
                        + bool_cfg["greaterThan"]["value"]
                    )
                if bool_cfg.get("lessThan", {}).get("active", False):
                    conds.append(
                        "cond"
                        + str(len(conds) + 1)
                        + " = {s} < "
                        + bool_cfg["lessThan"]["value"]
                    )
                cond = (
                    " | ".join(["cond{}".format(i + 1) for i, _ in enumerate(conds)])
                    if len(conds)
                    else "False"
                )
                conds.append(
                    "df.loc[:, '{name}'] = pd.Series("
                    + cond
                    + ", name='{name}', index={s}.index)"
                )
                return "\n".join(conds).format(s=s, name=self.name)
            return self._wrap_code(
                "pd.Series({s}.astype('{to_type}'), name='{name}', index={s}.index)".format(
                    s=s, to_type=to_type, name=self.name
                )
            )
        elif classifier == "F":  # str, int, hex
            if to_type == "hex":
                return self._wrap_code(
                    "pd.Series({s}.apply(float.hex), name='{name}', index={s}.index)".format(
                        s=s, name=self.name
                    )
                )
            return self._wrap_code(
                "pd.Series({s}.astype('{to_type}'), name='{name}', index={s}.index)".format(
                    s=s, to_type=to_type, name=self.name
                )
            )
        elif classifier == "D":  # str, int
            if to_type == "int":
                unit = self.cfg.get("unit") or "D"
                if unit == "YYYYMMDD":
                    return self._wrap_code(
                        "pd.Series({s}.dt.strftime('%Y%m%d').astype(int), name='{name}', index={s}.index)".format(
                            s=s, name=self.name
                        )
                    )
                if unit == "ms":
                    return (
                        "s = {s}\n"
                        "epoch = pd.Timestamp(0, tz='UTC').tz_convert(s.dt.tz)\n"
                        "df.loc[:, '{name}'] = pd.Series(\n"
                        "\t(s - epoch) // pd.Timedelta(milliseconds=1), name='{name}', index=s.index\n"
                        ")"
                    ).format(s=s, name=self.name)
                return (
                    "\nimport time\n\n"
                    "df.loc[:, '{name}'] = pd.Series(\n"
                    "\t{s}.apply(lambda x: time.mktime(x.timetuple())).astype(int),\n"
                    "\tname='{name}', index={s}.index\n"
                    ")"
                ).format(s=s, name=self.name)
            return self._wrap_code(
                "pd.Series({s}.dt.strftime('{fmt}'), name='{name}', index={s}.index)".format(
                    fmt=self.cfg.get("fmt") or "%Y%m%d", s=s, name=self.name
                )
            )
        elif classifier == "B":
            return self._wrap_code(
                "pd.Series({s}.astype('{to_type}'), name='{name}', index={s}.index)".format(
                    s=s, to_type=to_type, name=self.name
                )
            )
        raise NotImplementedError(
            "data type conversion not supported for dtype: {}".format(from_type)
        )


class TransformColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        group, col, agg = (self.cfg.get(p) for p in ["group", "col", "agg"])
        return pd.Series(
            data.groupby(group)[col].transform(pandas_util.agg_func(agg)),
            index=data.index,
            name=self.name,
        )

    def build_code(self):
        group, col, agg = (self.cfg.get(p) for p in ["group", "col", "agg"])
        code = (
            "pd.Series(\n"
            "\tdf.groupby(['{group}'])['{col}'].transform({agg}), index=df.index, name='{name}'\n"
            ")"
        ).format(
            name=self.name,
            col=col,
            agg=pandas_util.agg_func_code(agg),
            group="','".join(make_list(group)),
        )
        return "df.loc[:, '{name}'] = {code}".format(name=self.name, code=code)


def winsorize_series(s, **kwargs):
    # mstats.winsorize sorts missing values above all others, so they would use up the upper limit
    # and be overwritten with real values
    result = s.copy()
    valid = s.notnull()
    if valid.any():
        result[valid] = mstats.winsorize(s[valid].values, **kwargs)
    return result


class WinsorizeColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        group, col, limits, inclusive = (
            self.cfg.get(p) for p in ["group", "col", "limits", "inclusive"]
        )
        kwargs = {
            k: self.cfg[k]
            for k in ["limits", "inclusive"]
            if self.cfg.get(k) is not None
        }
        if len(group or []):
            winsorized_data = data.groupby(group)[col].transform(
                winsorize_series, **kwargs
            )
        else:
            winsorized_data = winsorize_series(data[col], **kwargs)
        return pd.Series(winsorized_data, index=data.index, name=self.name)

    def build_code(self):
        group, col, limits, inclusive = (
            self.cfg.get(p) for p in ["group", "col", "limits", "inclusive"]
        )
        winsorize_params = []
        if limits is not None:
            winsorize_params.append("limits=[{}]".format(", ".join(map(str, limits))))
        if inclusive is not None:
            winsorize_params.append(
                "inclusive=[{}]".format(", ".join(map(str, inclusive)))
            )
        if len(winsorize_params):
            winsorize_params = ", {}".format(", ".join(winsorize_params))
        else:
            winsorize_params = ""
        code = (
            "\nfrom scipy.stats import mstats\n\n"
            "def winsorize_series(s):\n"
            "\tresult = s.copy()\n"
            "\tvalid = s.notnull()\n"
            "\tif valid.any():\n"
            "\t\tresult[valid] = mstats.winsorize(s[valid].values{params})\n"
            "\treturn result\n\n"
        ).format(params=winsorize_params)
        if len(group or []):
            code += (
                "winsorized_data = df.groupby(['{group}'])['{col}'].transform(winsorize_series)\n"
            ).format(group="', '".join(make_list(group)), col=col)
        else:
            code += "winsorized_data = winsorize_series(df['{col}'])\n".format(col=col)
        code += "winsorized_data = pd.Series(winsorized_data, index=df.index, name='{name}')".format(
            name=self.name
        )
        return [code, "df.loc[:, '{name}'] = winsorized_data".format(name=self.name)]


ZERO_STD_ERROR = "Column consists of a constant value and z-score normalization will result in all nans!"


class ZScoreNormalizeColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col = self.cfg.get("col")
        if data[col].std() == 0:
            raise Exception(ZERO_STD_ERROR)
        return pd.Series(
            (data[col] - data[col].mean()) / data[col].std(ddof=0),
            index=data.index,
            name=self.name,
        )

    def build_code(self):
        col = self.cfg.get("col")
        return (
            "df.loc[:, '{name}'] = pd.Series(\n"
            "\t(df['{col}'] - df['{col}'].mean()) / df['{col}'].std(ddof=0), index=df.index, name='{name}'\n"
            ")"
        ).format(name=self.name, col=col)


class SimilarityNormalizeWrapper(object):
    def __init__(self, algo):
        self.algo = algo

    def distance(self, s0, s1):
        if s0 is None:
            raise TypeError("Argument s0 is NoneType.")
        if s1 is None:
            raise TypeError("Argument s1 is NoneType.")
        if s0 == s1:
            return 0.0
        m_len = max(len(s0), len(s1))
        if m_len == 0:
            return 0.0
        return self.algo.distance(s0, s1) / m_len


class SimilarityColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        left_col, right_col, algo = (self.cfg.get(p) for p in ["left", "right", "algo"])
        normalized = self.cfg.get("normalized", False)
        if algo == "levenshtein":
            if normalized:
                similarity = NormalizedLevenshtein()
            else:
                similarity = Levenshtein()
        elif algo == "damerau-leveneshtein":
            similarity = Damerau()
            if normalized:
                similarity = SimilarityNormalizeWrapper(similarity)
        elif algo == "jaro-winkler":
            similarity = JaroWinkler()
        elif algo == "jaccard":
            similarity = Jaccard(int(self.cfg.get("k", 3)))
            if normalized:
                similarity = SimilarityNormalizeWrapper(similarity)
        distances = apply(
            data[[left_col, right_col]].fillna(""),
            lambda rec: similarity.distance(*rec),
            axis=1,
        )
        return pd.Series(distances, index=data.index, name=self.name)

    def build_code(self):
        left_col, right_col, algo = (self.cfg.get(p) for p in ["left", "right", "algo"])
        normalized = self.cfg.get("normalized", False)
        import_str = ""
        if algo == "levenshtein":
            import_str = (
                "\nfrom strsimpy.levenshtein import Levenshtein\n"
                "similarity = Levenshtein()"
            )
            if normalized:
                import_str = (
                    "\nfrom strsimpy.normalized_levenshtein import NormalizedLevenshtein\n"
                    "similarity = NormalizedLevenshtein()"
                )
        elif algo == "damerau-leveneshtein":
            base_import = "from strsimpy.damerau import Damerau\nsimilarity = Damerau()"
            if normalized:
                import_str = (
                    "\nfrom dtale.column_builders import SimilarityNormalizeWrapper\n"
                    "{base_import}\nsimilarity = SimilarityNormalizeWrapper(similarity)"
                ).format(base_import=base_import)
            else:
                import_str = "\n{}".format(base_import)
        elif algo == "jaro-winkler":
            import_str = (
                "\nfrom strsimpy.jaro_winkler import JaroWinkler\n"
                "similarity = JaroWinkler()"
            )
        elif algo == "jaccard":
            base_import = (
                "\nfrom strsimpy.jaccard import Jaccard\n" "similarity = Jaccard({k})"
            ).format(k=int(self.cfg.get("k", 3)))
            if normalized:
                import_str = (
                    "\nfrom dtale.column_builders import SimilarityNormalizeWrapper\n"
                    "{base_import}\nsimilarity = SimilarityNormalizeWrapper(similarity)"
                ).format(base_import=base_import)
            else:
                import_str = "\n{}".format(base_import)

        return (
            "{import_str}\n"
            "distances = df[['{left}', '{right}']].fillna('').apply(lambda rec: similarity.distance(*rec), axis=1)\n"
            "df.loc[:, '{name}'] = pd.Series(distances, index=df.index, name='{name}')"
        ).format(name=self.name, left=left_col, right=right_col, import_str=import_str)


class StandardizedColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, algo = (self.cfg.get(p) for p in ["col", "algo"])
        if algo == "robust":
            try:
                from sklearn.preprocessing import RobustScaler

                transformer = RobustScaler()
            except ImportError:
                raise Exception(
                    "You must have at least scikit-learn 0.17.0 installed in order to use the RobustScaler!"
                )
        elif algo == "quantile":
            try:
                from sklearn.preprocessing import QuantileTransformer

                transformer = QuantileTransformer()
            except ImportError:
                raise Exception(
                    "You must have at least scikit-learn 0.19.0 installed in order to use the QuantileTransformer!"
                )
        elif algo == "power":
            try:
                from sklearn.preprocessing import PowerTransformer

                transformer = PowerTransformer(method="yeo-johnson", standardize=True)
            except ImportError:
                raise Exception(
                    "You must have at least scikit-learn 0.20.0 installed in order to use the PowerTransformer!"
                )
        standardized = transformer.fit_transform(data[[col]]).reshape(-1)
        return pd.Series(standardized, index=data.index, name=self.name)

    def build_code(self):
        col, algo = (self.cfg.get(p) for p in ["col", "algo"])
        import_str = ""
        if algo == "robust":
            import_str = (
                "\nfrom sklearn.preprocessing import RobustScaler\n"
                "transformer = RobustScaler()"
            )
        elif algo == "quantile":
            import_str = (
                "\nfrom sklearn.preprocessing import QuantileTransformer\n"
                "transformer = QuantileTransformer()"
            )
        elif algo == "power":
            import_str = (
                "\nfrom sklearn.preprocessing import PowerTransformer\n"
                "transformer = PowerTransformer(method='yeo-johnson', standardize=True)"
            )

        return (
            "{import_str}\n"
            "standardized = transformer.fit_transform(df[['{col}']]).reshape(-1)\n"
            "df.loc[:, '{name}'] = pd.Series(standardized, index=df.index, name='{name}')"
        ).format(name=self.name, col=col, import_str=import_str)


class EncoderColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, algo = (self.cfg.get(p) for p in ["col", "algo"])
        if algo == "one_hot":
            return pd.get_dummies(data, columns=[col], drop_first=True)
        elif algo == "ordinal":
            try:
                from sklearn.preprocessing import OrdinalEncoder

                is_nan = data[col].isnull()
                ordinals = (
                    OrdinalEncoder()
                    .fit_transform(data[[col]].astype("str"))
                    .reshape(-1)
                )
                return pd.Series(ordinals, index=data.index, name=self.name).where(
                    ~is_nan, 0
                )
            except ImportError:
                raise Exception(
                    "You must have at least scikit-learn 0.20.0 installed in order to use the OrdinalEncoder!"
                )
        elif algo == "label":
            try:
                from sklearn.preprocessing import LabelEncoder

                is_nan = data[col].isnull()
                labels = LabelEncoder().fit_transform(data[col].astype("str"))
                return pd.Series(labels, index=data.index, name=self.name).where(
                    ~is_nan, 0
                )
            except ImportError:
                raise Exception(
                    "You must have at least scikit-learn 0.12.0 installed in order to use the LabelEncoder!"
                )
        elif algo == "feature_hasher":
            try:
                from sklearn.feature_extraction import FeatureHasher

                n = int(self.cfg.get("n"))
                features = (
                    FeatureHasher(n_features=n, input_type="string")
                    .transform(data[[col]].fillna("nan").astype("str").values)
                    .toarray()
                )
                features = pd.DataFrame(features, index=data.index)
                features.columns = [
                    "{}_{}".format(col, col2) for col2 in features.columns
                ]
                return features
            except ImportError:
                raise Exception(
                    "You must have at least scikit-learn 0.13.0 installed in order to use the FeatureHasher!"
                )
        raise NotImplementedError("{} not implemented yet!".format(algo))

    def build_code(self):
        col, algo = (self.cfg.get(p) for p in ["col", "algo"])
        if algo == "one_hot":
            return (
                "dummies = pd.get_dummies(df, columns=['{col}'], drop_first=True)\n"
                "for i in range(len(dummies.columns)):\n"
                "\tnew_col = dummies.iloc[:, i]\n"
                "\tdf.loc[:, str(new_col.name)] = new_col"
            ).format(col=col)
        elif algo == "ordinal":
            return (
                "\nfrom sklearn.preprocessing import OrdinalEncoder\n"
                "is_nan = df['{col}'].isnull()\n"
                "ordinals = OrdinalEncoder().fit_transform(df[['{col}']].astype('str')).reshape(-1)\n"
                "df.loc[:, '{name}'] = pd.Series(ordinals, index=df.index, name='{name}').where(~is_nan, 0)"
            ).format(col=col, name=self.name)
        elif algo == "label":
            return (
                "\nfrom sklearn.preprocessing import LabelEncoder\n"
                "is_nan = df['{col}'].isnull()\n"
                "labels = LabelEncoder().fit_transform(df['{col}'].astype('str'))\n"
                "df.loc[:, '{name}'] = pd.Series(labels, index=df.index, name='{name}').where(~is_nan, 0)"
            ).format(col=col, name=self.name)
        elif algo == "feature_hasher":
            return (
                "\nfrom sklearn.feature_extraction import FeatureHasher\n"
                "hasher = FeatureHasher(n_features={n}, input_type='string')\n"
                "features = hasher.transform(df[['{col}']].fillna('nan').astype('str').values).toarray()\n"
                "features = pd.DataFrame(features, index=df.index)\n"
                "features.columns = ['{col}_' + str(col2) for col2 in features.columns]\n"
                "for i in range(len(features.columns)):\n"
                "\tnew_col = features.iloc[:, i]\n"
                "\tdf.loc[:, str(new_col.name)] = new_col"
            ).format(n=self.cfg.get("n"), col=col)
        return ""


printable = r"\w \!\"#\$%&\'\(\)\*\+,\-\./:;<»«؛،ـ\=>\?@\[\\\]\^_\`\{\|\}~"

# Control and format characters. This leaves out whitespace like tabs and newlines, and
# also the zero-width joiners, which are part of some emojis and of words in some languages.
hidden_chars = six.u(
    "\x00-\x08\x0e-\x1f\x7f\u061c\u180e\u200b\u200e\u200f\u202a-\u202e"
    "\u2060-\u2064\u2066-\u206f\ufeff\ufff9-\ufffb"
)
if six.PY3:
    # in python 2 these would also match the bytes of other characters
    hidden_chars += "\x80-\x84\x86-\x9f\xad"


def get_cleaner_configs():
    return [
        dict(
            value="drop_multispace", label=text("Replace Multi-Space w/ Single-Space")
        ),
        dict(value="drop_punctuation", label=text("Remove Punctuation")),
        dict(value="stopwords", label=text("Drop Stop Words")),
        dict(value="nltk_stopwords", label=text("Drop NLTK Stop Words")),
        dict(value="drop_numbers", label=text("Remove Numbers")),
        dict(value="keep_alpha", label=text("Keep Only Alpha")),
        dict(value="normalize_accents", label=text("Normalize Accent Characters")),
        dict(value="drop_all_space", label=text("Remove Spaces")),
        dict(value="drop_repeated_words", label=text("Drop Repeated Words")),
        dict(
            value="add_word_number_space",
            label=text("Add Space Between Word and Numbers"),
        ),
        dict(value="drop_repeated_chars", label=text("Remove Repeated Chars")),
        dict(value="update_case", label=text("Update Word Case")),
        dict(
            value="space_vals_to_empty",
            label=text("Update Space Values to Empty String"),
        ),
        dict(value="hidden_chars", label=text("Remove Hidden Characters")),
        dict(value="replace_hyphen_w_space", label=text("Replace Hyphens w/ Space")),
    ]


def apply_to_text(s, func):
    """
    Applies a function to the values of a column & leaves its missing values as they are.
    """
    return apply(s, lambda x: x if pd.isnull(x) else func(x))


def clean(s, cleaner, cfg):
    replace_kwargs = {}
    if pandas_util.is_pandas2():
        replace_kwargs["regex"] = True

    if cleaner == "drop_multispace":
        return s.str.replace(r"[ ]+", " ", **replace_kwargs)
    elif cleaner == "drop_punctuation":
        if six.PY3:
            return apply_to_text(
                s, lambda x: x.translate(str.maketrans("", "", string.punctuation))
            )
        return apply_to_text(s, lambda x: x.translate(None, string.punctuation))
    elif cleaner == "stopwords":
        stopwords = cfg.get("stopwords") or []

        def clean_stopwords(x):
            return " ".join([w for w in x.split(" ") if w not in stopwords])

        return apply_to_text(s, clean_stopwords)
    elif cleaner == "nltk_stopwords":
        language = cfg.get("language") or "english"
        try:
            import nltk

            nltk.download("stopwords")
            nltk.download("punkt")

            nltk_stopwords_set = set(nltk.corpus.stopwords.words(language))

            def clean_nltk_stopwords(x):
                return " ".join(
                    [
                        w
                        for w in nltk.tokenize.word_tokenize(x)
                        if w not in nltk_stopwords_set
                    ]
                )

            return apply_to_text(s, clean_nltk_stopwords)
        except ImportError:
            raise Exception(
                "You must install the 'nltk' package in order to use this cleaner!"
            )
    elif cleaner == "drop_numbers":
        return s.str.replace(r"[\d]+", "", **replace_kwargs)
    elif cleaner == "keep_alpha":
        return apply_to_text(s, lambda x: "".join(c for c in x if c.isalpha()))
    elif cleaner == "normalize_accents":
        normalizer = "NFKD"
        if not six.PY3:
            normalizer = normalizer.decode("utf-8")
        return apply_to_text(
            s,
            lambda x: unicodedata.normalize(
                normalizer,
                "{}".format(x) if six.PY3 else "{}".format(x).decode("utf-8"),
            )
            .encode("ASCII", "ignore")
            .decode("utf-8"),
        )
    elif cleaner == "drop_all_space":
        return s.str.replace(r"[ ]+", "", **replace_kwargs)
    elif cleaner == "drop_repeated_words":

        def drop_repeats(val):
            def _load():
                val_segs = val.split(" ")
                for i, v2 in enumerate(val_segs):
                    if i == 0:
                        yield v2
                    elif val_segs[i - 1] != v2:
                        yield v2

            return " ".join(list(_load()))

        return apply_to_text(s, drop_repeats)
    elif cleaner == "add_word_number_space":
        return s.str.replace(r"(\d+(\.\d+)?)", r" \1 ", **replace_kwargs)
    elif cleaner == "drop_repeated_chars":

        def drop_repeats(val):
            def _load():
                for i, v2 in enumerate(val):
                    if i == 0:
                        yield v2
                    elif val[i - 1] != v2:
                        yield v2

            return "".join(list(_load()))

        return apply_to_text(s, drop_repeats)
    elif cleaner == "update_case":
        case = cfg.get("caseType")
        return getattr(s.str, case)()
    elif cleaner == "space_vals_to_empty":
        return s.str.replace(r"^[ ]+$", "", **replace_kwargs)
    elif cleaner == "underscore_to_space":
        return s.str.replace("_", " ", **replace_kwargs)
    elif cleaner == "hidden_chars":
        return s.str.replace("[" + hidden_chars + "]+", "", **replace_kwargs)
    elif cleaner == "replace_hyphen_w_space":
        return s.str.replace(r"[‐᠆﹣－⁃−\-]+", " ", **replace_kwargs)
    return s


def clean_code(cleaner, cfg):
    replace_kwargs = ""
    if pandas_util.is_pandas2():
        replace_kwargs = ", regex = True"

    if cleaner == "drop_multispace":
        return ["s = s.str.replace(r'[ ]+', ' '{})".format(replace_kwargs)]
    elif cleaner == "drop_punctuation":
        if six.PY3:
            return [
                "import string\n",
                "s = s.map(lambda x: x.translate(str.maketrans('', '', string.punctuation)), na_action='ignore')",
            ]
        return [
            "import string\n",
            "s = s.map(lambda x: x.translate(None, string.punctuation), na_action='ignore')",
        ]
    elif cleaner == "stopwords":
        stopwords = cfg.get("stopwords") or []
        return [
            "def clean_stopwords(x):",
            "\treturn ' '.join([w for w in x.split(' ') if w not in {!r}])".format(
                list(stopwords)
            ),
            "s = s.map(clean_stopwords, na_action='ignore')",
        ]
    elif cleaner == "nltk_stopwords":
        return [
            "import nltk\n",
            "nltk.download('stopwords')",
            "nltk.download('punkt')\n",
            "nltk_stopwords_set = set(nltk.corpus.stopwords.words('{}'))\n".format(
                cfg.get("language") or "english"
            ),
            "def clean_nltk_stopwords(x):",
            "\treturn ' '.join(",
            "\t\t[w for w in nltk.tokenize.word_tokenize(x) if w not in nltk_stopwords_set]",
            "\t)",
            "s = s.map(clean_nltk_stopwords, na_action='ignore')",
        ]
    elif cleaner == "drop_numbers":
        return ["""s = s.str.replace(r'[\\d]+', ''{})""".format(replace_kwargs)]
    elif cleaner == "keep_alpha":
        return [
            "s = s.map(lambda x: ''.join(c for c in x if c.isalpha()), na_action='ignore')"
        ]
    elif cleaner == "normalize_accents":
        return [
            "import unicodedata\n",
            "s = s.map(",
            "\tlambda x: unicodedata.normalize('NFKD', u'{}'.format(x)).encode('ASCII', 'ignore').decode('utf-8'),",
            "\tna_action='ignore'",
            ")",
        ]
    elif cleaner == "drop_all_space":
        return ["s = s.str.replace(r'[ ]+', ''{})".format(replace_kwargs)]
    elif cleaner == "drop_repeated_words":
        return [
            "def drop_repeated_words(val):",
            "\tdef _load():",
            "\t\tval_segs = val.split(' ')",
            "\t\tfor i, v2 in enumerate(val_segs):",
            "\t\t\tif i == 0:",
            "\t\t\t\tyield v2",
            "\t\t\telif val_segs[i - 1] != v2:",
            "\t\t\t\tyield v2",
            "\treturn ' '.join(list(_load()))",
            "s = s.map(drop_repeated_words, na_action='ignore')",
        ]
    elif cleaner == "add_word_number_space":
        return [
            "s = s.str.replace(r'(\\d+(\\.\\d+)?)', r' \\1 '{})".format(replace_kwargs)
        ]
    elif cleaner == "drop_repeated_chars":
        return [
            "def drop_repeated_chars(val):",
            "\tdef _load():",
            "\t\tfor i, v2 in enumerate(val):",
            "\t\t\tif i == 0:",
            "\t\t\t\tyield v2",
            "\t\t\telif val[i - 1] != v2:",
            "\t\t\t\tyield v2",
            "\treturn ''.join(list(_load()))",
            "s = s.map(drop_repeated_chars, na_action='ignore')",
        ]
    elif cleaner == "update_case":
        case = cfg.get("caseType")
        return ["s = s.str.{}()".format(case)]
    elif cleaner == "space_vals_to_empty":
        return ["s = s.str.replace(r'^[ ]+$', ''{})".format(replace_kwargs)]
    elif cleaner == "underscore_to_space":
        return ["s = s.str.replace('_', ' '{})".format(replace_kwargs)]
    elif cleaner == "hidden_chars":
        return [
            "hidden_chars = {!r}".format(hidden_chars),
            "s = s.str.replace('[' + hidden_chars + ']+', ''{})".format(replace_kwargs),
        ]
    elif cleaner == "replace_hyphen_w_space":
        return ["s = s.str.replace(r'[‐᠆﹣－⁃−-]+', ' '{})".format(replace_kwargs)]
    return []


class CleaningColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, cleaners = (self.cfg.get(p) for p in ["col", "cleaners"])
        s = data[col]
        for cleaner in cleaners:
            s = clean(s, cleaner, self.cfg)
        return s

    def build_code(self):
        col, cleaners = (self.cfg.get(p) for p in ["col", "cleaners"])
        code = ["s = df['{col}']".format(col=col)]
        for cleaner in cleaners:
            code += clean_code(cleaner, self.cfg)
        code.append(
            "df.loc[:, '{name}'] = pd.Series(s, index=df.index, name='{name}')".format(
                name=self.name
            )
        )
        return code


class DiffColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, periods = (self.cfg.get(p) for p in ["col", "periods"])
        return pd.Series(data[col].diff(int(periods)), index=data.index, name=self.name)

    def build_code(self):
        col, periods = (self.cfg.get(p) for p in ["col", "periods"])
        return "df.loc[:, '{name}'] = pd.Series(df['{col}'].diff({periods}), index=df.index, name='{name}')".format(
            name=self.name, col=col, periods=periods
        )


class TimeseriesDataSlopeBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col = self.cfg.get("col")
        diffs = data[col].diff().bfill()
        diffs.loc[diffs < 0] = -1
        diffs.loc[diffs > 0] = 1
        g = (~(diffs == diffs.shift(1))).cumsum()
        return pd.Series(g, index=data.index, name=self.name)

    def build_code(self):
        col = self.cfg.get("col")
        return [
            "diffs = df['{}'].diff().bfill()".format(col),
            "diffs.loc[diffs < 0] = -1",
            "diffs.loc[diffs > 0] = 1",
            "g = (~(diffs == diffs.shift(1))).cumsum()",
            "df.loc[:, '{name}'] = pd.Series(g, index=df.index, name='{name}')".format(
                name=self.name
            ),
        ]


class RollingBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def _get_props(self):
        col, comp, window, center = (
            self.cfg.get(p) for p in ["col", "comp", "window", "center"]
        )
        rolling_kwargs = {
            p: self.cfg[p]
            for p in ["min_periods", "center", "win_type", "on", "closed"]
            if self.cfg.get(p) is not None
        }
        window = int(window)
        if rolling_kwargs.get("min_periods"):
            rolling_kwargs["min_periods"] = int(rolling_kwargs["min_periods"])
        return col, comp, window, center, rolling_kwargs

    def build_column(self, data):
        col, comp, window, center, rolling_kwargs = self._get_props()
        if rolling_kwargs.get("on"):
            vals = data[[col, rolling_kwargs["on"]]].rolling(window, **rolling_kwargs)[
                col
            ]
        else:
            vals = data[col].rolling(window, **rolling_kwargs)
        vals = getattr(vals, comp)()
        return pd.Series(vals, index=data.index, name=self.name)

    def build_code(self):
        col, comp, window, center, rolling_kwargs = self._get_props()
        rolling_kwargs_str = []
        if rolling_kwargs.get("min_periods"):
            rolling_kwargs_str.append(
                "min_periods={}".format(rolling_kwargs["min_periods"])
            )
        if rolling_kwargs.get("center"):
            rolling_kwargs_str.append("center=True")
        for p in ["win_type", "on", "closed"]:
            if rolling_kwargs.get(p):
                rolling_kwargs_str.append("{}='{}'".format(p, rolling_kwargs[p]))
        rolling_kwargs_str = ", ".join(rolling_kwargs_str)
        if rolling_kwargs.get("on"):
            code = [
                "rolling_vals = df[['{}', '{}']].rolling(".format(
                    col, rolling_kwargs["on"]
                ),
                "\t{}{}".format(
                    window,
                    "" if not rolling_kwargs_str else ", {}".format(rolling_kwargs_str),
                ),
                ")['{}'].{}()".format(col, comp),
            ]
        else:
            code = [
                "rolling_vals = df['{col}'].rolling({window}{kwargs}).{comp}()".format(
                    col=col,
                    window=window,
                    kwargs=(
                        ""
                        if not rolling_kwargs_str
                        else ", {}".format(rolling_kwargs_str)
                    ),
                    comp=comp,
                )
            ]
        return code + [
            "df.loc[:, '{name}'] = pd.Series(rolling_vals, index=df.index, name='{name}')".format(
                name=self.name
            )
        ]


class ExponentialSmoothingBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, alpha = (self.cfg.get(p) for p in ["col", "alpha"])
        alpha = float(alpha)
        s = data[col].values
        result = [s[0]]
        for n in range(1, len(s)):
            if pd.isnull(s[n]) or pd.isnull(result[n - 1]):
                # repeat the last value until there is data again
                result.append(result[n - 1] if pd.isnull(s[n]) else s[n])
            else:
                result.append(alpha * s[n] + (1 - alpha) * result[n - 1])
        return pd.Series(result, index=data.index, name=self.name)

    def build_code(self):
        col, alpha = (self.cfg.get(p) for p in ["col", "alpha"])
        return [
            "s = df['{}'].values".format(col),
            "result = [s[0]]",
            "for n in range(1, len(s)):",
            "\tif pd.isnull(s[n]) or pd.isnull(result[n - 1]):",
            "\t\tresult.append(result[n - 1] if pd.isnull(s[n]) else s[n])",
            "\telse:",
            "\t\tresult.append({alpha} * s[n] + (1 - {alpha}) * result[n - 1])".format(
                alpha=alpha
            ),
            "df.loc[:, '{name}'] = pd.Series(result, index=df.index, name='{name}')".format(
                name=self.name
            ),
        ]


class CumsumColumnBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        cols = self.cfg.get("cols")
        group = self.cfg.get("group")
        if group:
            s = data.groupby(group)[cols]
        else:
            s = data[cols]
        kwargs = {}
        if not pandas_util.is_pandas3():
            kwargs["axis"] = 0
        s = s.cumsum(**kwargs)
        s.columns = ["{}{}".format(col, self.name) for col in s.columns]
        return pd.DataFrame(s, index=data.index)

    def build_code(self):
        cols = self.cfg.get("cols")
        group = self.cfg.get("group")
        group_code = ""
        if group:
            group_code = ".groupby(['{}'])".format("','".join(make_list(group)))
        return (
            "cumsum = pd.DataFrame(df{group}[['{cols}']].cumsum({axis}), index=df.index)\n"
            "for i in range(len(cumsum.columns)):\n"
            "\tnew_col = cumsum.iloc[:, i]\n"
            "\tdf.loc[:, str(new_col.name) + '{name}'] = new_col"
        ).format(
            name=self.name,
            cols="','".join(cols),
            group=group_code,
            axis="" if pandas_util.is_pandas3() else "axis=0",
        )


class ShiftBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def _load_fill_value(self):
        # this is always text if it comes from the popup
        value, dtype = (self.cfg.get(p) for p in ["fillValue", "dtype"])
        if value is None or not pandas_util.check_pandas_version("0.24.0"):
            return None
        classifier = classify_type(dtype)
        if classifier == "S":
            return value
        if isinstance(value, six.string_types):
            value = value.strip()
            if value.lower() in ["", "nan", "none"]:
                return None
        if classifier == "I":
            try:
                return int(value)
            except ValueError:
                return float(value)
        if classifier == "F":
            return float(value)
        if classifier == "B":
            bools = {"true": True, "1": True, "false": False, "0": False}
            if str(value).lower() not in bools:
                raise ValueError("{!r} is not a boolean".format(value))
            return bools[str(value).lower()]
        if classifier == "D":
            return pd.Timestamp(value)
        return value

    def build_column(self, data):
        col, periods = (self.cfg.get(p) for p in ["col", "periods"])
        kwargs = {}
        fill_value = self._load_fill_value()
        if fill_value is not None:
            kwargs["fill_value"] = fill_value
        return pd.Series(
            data[col].shift(periods or 1, **kwargs), index=data.index, name=self.name
        )

    def build_code(self):
        col, periods = (self.cfg.get(p) for p in ["col", "periods"])
        kwargs = ""
        fill_value = self._load_fill_value()
        if isinstance(fill_value, pd.Timestamp):
            kwargs = ", fill_value=pd.Timestamp({!r})".format(str(fill_value))
        elif fill_value is not None:
            kwargs = ", fill_value={!r}".format(fill_value)
        return (
            "df.loc[:, '{name}'] = pd.Series(\n"
            "\tdf['{col}'].shift({periods}{kwargs}), index=df.index, name='{name}'\n"
            ")"
        ).format(name=self.name, col=col, periods=periods or 1, kwargs=kwargs)


# aggregations which expanding windows don't have their own version of
EXPANDING_FUNCS = dict(
    mad=(pandas_util.mad, pandas_util.MAD_CODE),
    prod=(lambda s: s.prod(), "lambda s: s.prod()"),
)


class ExpandingBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, periods, agg = (self.cfg.get(p) for p in ["col", "periods", "agg"])
        expanding = data[col].expanding(periods or 1)
        if agg in EXPANDING_FUNCS:
            values = expanding.apply(EXPANDING_FUNCS[agg][0], raw=False)
        else:
            values = getattr(expanding, agg)()
        return pd.Series(values, index=data.index, name=self.name)

    def build_code(self):
        col, periods, agg = (self.cfg.get(p) for p in ["col", "periods", "agg"])
        if agg in EXPANDING_FUNCS:
            agg_code = "apply({}, raw=False)".format(EXPANDING_FUNCS[agg][1])
        else:
            agg_code = "{}()".format(agg)
        return (
            "df.loc[:, '{name}'] = pd.Series(\n"
            "\tdf['{col}'].expanding({periods}).{agg_code}, index=df.index, name='{name}'\n"
            ")"
        ).format(name=self.name, col=col, periods=periods or 1, agg_code=agg_code)


class SubstringBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, start, end = (self.cfg.get(p) for p in ["col", "start", "end"])
        start = int(start)
        end = int(end)
        s = data[col].str[:end] if start == 0 else data[col].str.slice(start, end)
        return pd.Series(s, index=data.index, name=self.name)

    def build_code(self):
        col, start, end = (self.cfg.get(p) for p in ["col", "start", "end"])
        if start == 0:
            return (
                "df.loc[:, '{name}'] = pd.Series(df['{col}'].str[:{end}], index=df.index, name='{name}')"
            ).format(name=self.name, col=col, end=end)
        return (
            "df.loc[:, '{name}'] = pd.Series(\n"
            "\tdf['{col}'].str.slice({start}, {end}), index=df.index, name='{name}'\n"
            ")"
        ).format(name=self.name, col=col, start=start, end=end)


class SplitBuilder(object):
    def __init__(self, name, cfg):
        self.name = name
        self.cfg = cfg

    def build_column(self, data):
        col, delimiter = (self.cfg.get(p) for p in ["col", "delimiter"])
        splits = data[col].str.split(delimiter, expand=True)
        splits.columns = ["{}_{}".format(self.name, col2) for col2 in splits.columns]
        return splits

    def build_code(self):
        col, delimiter = (self.cfg.get(p) for p in ["col", "delimiter"])
        return (
            "splits = df['{col}'].str.split({delimiter}, expand=True)\n"
            "splits.columns = ['{name}_' + str(col2) for col2 in splits.columns]\n"
            "for i in range(len(splits.columns)):\n"
            "\tnew_col = splits.iloc[:, i]\n"
            "\tdf.loc[:, str(new_col.name)] = new_col"
        ).format(col=col, delimiter=repr(delimiter), name=self.name)
