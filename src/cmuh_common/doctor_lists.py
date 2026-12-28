"""總覽目前是哪一科，以及換科之前每一科各自的醫師名單。

目前這一科的名單仍在 `doctors.json`（所有功能都讀那一份）；這裡只記科別和其他科，換回來時才能還原。
"""
from __future__ import annotations

from typing import NamedTuple

from cmuh_common.config_io import load_json_dict_ex
from cmuh_common.doctor_directory import HOME
from cmuh_common.paths import get_conf_path

FILE = "doctor_lists.json"
Rows = list[tuple[str, str]]            # （代號, 姓名）


class Lists(NamedTuple):
    department: str
    others: dict[str, Rows]
    readable: bool = True       # 檔案暫時讀不到時不可以寫回去，會蓋掉其他科的名單
    mine: str = ""              # 「我是哪一位」：總覽裡這位醫師的名字下面畫一條線；空的是不標


def load() -> Lists:
    """沒有檔案、或內容看不懂時就是皮膚科。"""
    data, status = load_json_dict_ex(get_conf_path(FILE), {}, merge_defaults=False)
    department, others = data.get("department"), data.get("others")
    kept = {str(name): _rows(value) for name, value in (others.items() if isinstance(others, dict) else ())
            if isinstance(value, list) and (_rows(value) or not value)}         # 使用者刪光的留著空的；看不懂的當作沒有
    mine = data.get("mine")
    return Lists(department if isinstance(department, str) and department else HOME, kept, status != "error", mine if isinstance(mine, str) else "")


def _rows(value: object) -> Rows:
    return [(str(row[0]), str(row[1])) for row in value if isinstance(row, list) and len(row) == 2] if isinstance(value, list) else []


def write(lists: Lists) -> tuple[str, object]:
    """和醫師名單同一筆交易寫入的（路徑, 內容）。"""
    return get_conf_path(FILE), {"department": lists.department, "others": {name: [list(row) for row in rows] for name, rows in lists.others.items()},
                                **({"mine": lists.mine} if lists.mine else {})}
