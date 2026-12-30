"""The exported code of reshaped, stacked and merged data has to build what is shown in the grid."""

import json

import pandas as pd
import pytest

import dtale.global_state as global_state
from dtale.app import build_app

app = build_app(url="http://localhost:40000")


def source_data():
    return pd.DataFrame(
        dict(
            date=pd.to_datetime(
                ["2020-01-01", "2020-01-02", "2020-02-01", "2020-02-02"]
            ),
            key=["a", "a", "b", "c"],
            val=[1, 2, 3, 4],
            other=[5, 6, 7, 8],
        )
    )


def assert_export_matches(client, data_id, scope):
    code = client.get("/dtale/code-export/{}".format(data_id)).get_json()["code"]
    exec(code, scope)
    pd.testing.assert_frame_equal(
        scope["df"],
        global_state.get_data(data_id),
        check_index_type=False,
        check_like=True,  # the grid moves locked index columns to the front
    )


def startup(data):
    from dtale.views import startup

    return startup(data=data, ignore_duplicate=True)._data_id


def aggregate(index=None, func=None, cols=None):
    agg = dict(type="func" if func else "col", func=func, cols=cols)
    return dict(index=index, agg=agg)


RESHAPERS = [
    ("pivot", dict(index=["key"], columns=["date"], values=["val"], aggfunc="sum")),
    ("pivot", dict(index=["key"], columns=["date"], values=["val"])),
    (
        "pivot",
        dict(index=["key"], columns=["date"], values=["val", "other"], aggfunc="sum"),
    ),
    (
        "pivot",
        dict(
            index=["date"],
            columns=["key"],
            values=["val"],
            aggfunc="sum",
            columnNameHeaders=True,
        ),
    ),
    ("aggregate", aggregate(["key"], "sum", ["val"])),
    ("aggregate", aggregate(["key"], "sum", ["val", "other"])),
    ("aggregate", aggregate(["key"], "max")),
    ("aggregate", aggregate(["key"], "gmean", ["val"])),
    ("aggregate", aggregate(["key"], "count_pct")),
    ("aggregate", aggregate(["key"], cols=dict(val=["sum", "mean"], other=["count"]))),
    ("aggregate", aggregate(["key"], cols=dict(key=["str_joiner"], val=["gmean"]))),
    ("aggregate", aggregate(func="sum", cols=["val", "other"])),
    ("aggregate", aggregate(func="gmean", cols=["val", "other"])),
    ("aggregate", aggregate(cols=dict(val=["sum", "mean"], other=["count"]))),
    ("transpose", dict(index=["date"], columns=["val"])),
    ("transpose", dict(index=["date"], columns=["val", "other"])),
    ("transpose", dict(index=["date", "key"], columns=["val"])),
    ("resample", dict(index="date", columns=["val"], freq="M", agg="sum")),
    ("resample", dict(index="date", columns=["val", "other"], freq="M", agg="mean")),
]


@pytest.mark.unit
@pytest.mark.parametrize("shape_type,cfg", RESHAPERS)
def test_reshaper_export(shape_type, cfg):
    global_state.clear_store()
    data_id = startup(source_data())
    with app.test_client() as client:
        response = client.get(
            "/dtale/reshape/{}".format(data_id),
            query_string=dict(output="new", type=shape_type, cfg=json.dumps(cfg)),
        ).get_json()
        assert "error" not in response, response.get("error")
        assert_export_matches(client, response["data_id"], dict(df=source_data()))


def dataset(data_id, columns=None, index=None, suffix=None):
    return dict(dataId=data_id, columns=columns or [], index=index, suffix=suffix)


@pytest.mark.unit
@pytest.mark.parametrize(
    "action,config,datasets",
    [
        ("stack", dict(ignoreIndex=False), [{}, {}]),
        ("stack", dict(ignoreIndex=True), [dict(columns=["key", "val"]), {}]),
        (
            "merge",
            dict(how="inner"),
            [dict(columns=["val"], index=["key"]), dict(columns=["w"], index=["key"])],
        ),
        (
            "merge",
            dict(how="outer", sort=True, indicator=True),
            [
                dict(columns=["val"], index=["key"], suffix="l"),
                dict(columns=["w"], index=["key"]),
            ],
        ),
        (
            "merge",
            dict(how="left"),
            [
                dict(columns=["val"], index=["key"]),
                dict(columns=["w"], index=["key"]),
                dict(columns=["val"], index=["key"], suffix="3"),
            ],
        ),
    ],
)
def test_combine_export(action, config, datasets):
    frames = [
        pd.DataFrame(dict(key=["a", "b"], val=[1, 2])),
        pd.DataFrame(dict(key=["a", "c"], w=[3, 4])),
        pd.DataFrame(dict(key=["a", "b"], val=[5, 6])),
    ]
    global_state.clear_store()
    ids = [startup(frame) for frame in frames[: len(datasets)]]
    datasets = [dataset(data_id, **cfg) for data_id, cfg in zip(ids, datasets)]
    with app.test_client() as client:
        response = client.post(
            "/dtale/merge",
            json=dict(
                action=action,
                config=json.dumps(config),
                datasets=json.dumps(datasets),
            ),
        ).get_json()
        assert "error" not in response, response.get("error")
        assert_export_matches(client, response["data_id"], dict(pd=pd))
