"""Regression for issue #13: unmatched pool must not IndexError in achieve UP check."""

from __future__ import annotations

import importlib.util
import sys
import types
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import MagicMock


TZ_CN = timezone(timedelta(hours=8))


def _stub_nonebot() -> None:
    if "nonebot" in sys.modules:
        return
    nonebot = types.ModuleType("nonebot")
    nonebot.log = types.ModuleType("nonebot.log")
    nonebot.log.logger = MagicMock()
    nonebot.utils = types.ModuleType("nonebot.utils")
    nonebot.utils.run_sync = lambda func: func
    sys.modules["nonebot"] = nonebot
    sys.modules["nonebot.log"] = nonebot.log
    sys.modules["nonebot.utils"] = nonebot.utils


_stub_nonebot()

pkg = types.ModuleType("nonebot_plugin_gachalogs")
pkg.__path__ = []  # type: ignore[attr-defined]
sys.modules["nonebot_plugin_gachalogs"] = pkg

meta = types.ModuleType("nonebot_plugin_gachalogs.__meta__")
meta.GACHA_TYPE = {
    "301": "角色活动祈愿",
    "302": "武器活动祈愿",
    "200": "常驻祈愿",
}


def datetime_with_tz(value: str, fmt: str | None = None):
    if fmt:
        return datetime.strptime(value, fmt).replace(tzinfo=TZ_CN)
    # Mirror plugin: naive local times are treated as UTC+8
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=TZ_CN)


meta.datetime_with_tz = datetime_with_tz
meta.POOL_INFO = [
    {
        "Type": 301,
        "Name": "晨风之诗",
        "From": "2024-03-13T18:00:00+08:00",
        "To": "2024-04-02T17:59:00+08:00",
        "UpOrangeList": ["阿蕾奇诺"],
        "UpPurpleList": [],
    }
]
sys.modules["nonebot_plugin_gachalogs.__meta__"] = meta

# Force reload gacha_achieve against current file contents
sys.modules.pop("nonebot_plugin_gachalogs.gacha_achieve", None)
spec = importlib.util.spec_from_file_location(
    "nonebot_plugin_gachalogs.gacha_achieve",
    Path(__file__).resolve().parents[1]
    / "nonebot_plugin_gachalogs"
    / "gacha_achieve.py",
)
mod = importlib.util.module_from_spec(spec)
sys.modules["nonebot_plugin_gachalogs.gacha_achieve"] = mod
assert spec.loader is not None
spec.loader.exec_module(mod)


def test_unmatched_event_pool_five_star_does_not_raise():
    logs = {
        "301": [
            {
                "gacha_type": "301",
                "rank_type": "5",
                "name": "希格雯",
                "item_type": "角色",
                "time": "2024-05-01 12:00:00",
            }
        ],
        "302": [],
        "200": [],
    }

    analysis = mod.getLogsAnalysis(logs)
    assert len(analysis["five"]) == 1
    assert analysis["five"][0]["name"] == "希格雯"
    assert analysis["five"][0]["up"] is False


def test_matched_event_pool_five_star_keeps_up_flag():
    logs = {
        "301": [
            {
                "gacha_type": "301",
                "rank_type": "5",
                "name": "阿蕾奇诺",
                "item_type": "角色",
                "time": "2024-03-20 12:00:00",
            }
        ],
        "302": [],
        "200": [],
    }

    analysis = mod.getLogsAnalysis(logs)
    assert len(analysis["five"]) == 1
    assert analysis["five"][0]["up"] is True
