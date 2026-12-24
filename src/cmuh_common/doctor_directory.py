"""全院門診醫師名單：用姓名、科別或代號找醫師。資料在 `doctor_directory_data.py`，來自院方公開的門診表。

固定看診時間是整理名單那天的，只用來認人；實際門診和人數一律由主程式向院方即時查。
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import NamedTuple

from cmuh_common.doctor_directory_data import DOCTORS, GROUPS, TABLES

_DAYS = "一二三四五六日"
HOME = "皮膚科"             # 沒選過科別的電腦


class Doctor(NamedTuple):
    code: str
    name: str
    departments: tuple[str, ...]    # 第一個是主要的科
    times: tuple[str, ...]          # 「1上午」：星期、時段

    @property
    def schedule(self) -> str:
        """「週一上午、週三下午晚上」。"""
        days: dict[str, str] = {}
        for time in self.times:
            days[time[0]] = days.get(time[0], "") + time[1:]
        return "、".join(f"週{_DAYS[int(day) - 1]}{parts}" for day, parts in days.items())


@lru_cache(maxsize=1)
def everyone() -> tuple[Doctor, ...]:
    return tuple(Doctor(code, name, tuple(departments.split("、")), tuple(times.split())) for code, name, departments, times in DOCTORS)


def group_of(department: str) -> str:
    """科別在哪一個分類；不認得的回空字串。"""
    return next((title for title, names in GROUPS if department in names), "")


def of(department: str) -> list[Doctor]:
    """這一科門診表上的所有醫師。"""
    return [doctor for doctor in everyone() if department in doctor.departments]


def table_of(department: str) -> str:
    """總院門診表的代碼；沒有的（兒童醫院）是空字串。"""
    return TABLES.get(department, "")


def by_code(code: str) -> Doctor | None:
    wanted = clean_code(code)
    return next((doctor for doctor in everyone() if doctor.code == wanted), None)


def clean_code(text: str) -> str:
    """「d34899」「34899」「 D34899 」都是 D34899；六位數字的代號沒有 D。"""
    code = re.sub(r"\s", "", unicodedata.normalize("NFKC", text)).upper()
    return f"D{code}" if re.fullmatch(r"\d{4,5}", code) else code


def find(query: str) -> list[Doctor]:
    """姓名符合的優先；沒有才看科別。打「骨科 陳」會找骨科姓陳的。"""
    words = unicodedata.normalize("NFKC", query).upper().removesuffix("醫師").split()
    if not words:
        return []
    if len(words) == 1 and re.fullmatch(r"D?\d+", words[0]):
        digits = words[0].removeprefix("D")
        return sorted((one for one in everyone() if one.code.removeprefix("D").startswith(digits)), key=lambda one: (len(one.code), one.code))
    if len(words) == 1 and (named := [one for one in everyone() if words[0] in one.name]):
        return sorted(named, key=lambda one: not one.name.startswith(words[0]))
    found = [one for one in everyone() if all(word in one.name or _in_department(one, word) for word in words)]
    return sorted(found, key=lambda one: not any(word in one.departments[0] for word in words))


def _in_department(doctor: Doctor, word: str) -> bool:
    return any(word in name for name in doctor.departments)
