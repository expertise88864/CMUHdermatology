"""總覽、門診動態的共用規則和更新說明（使用者 2026-12-30）。"""
import json

from cmuh_common.refresh_policy import clinic_old_after_seconds, clinic_refresh_seconds
from main_window import whats_new
from main_window.week_choice import week_name


def test_a_normal_gap_between_two_readings_is_never_called_old():
    for hour in range(24):
        longest = max(clinic_refresh_seconds(hour) for _ in range(300))
        assert clinic_old_after_seconds(hour) >= 1.5 * longest


# ── 更新後說改了什麼 ──────────────────────────────────────────────────
def test_the_news_is_told_once(tmp_path):
    path, told = str(tmp_path / "seen.json"), []
    for _ in range(2):
        whats_new.tell_once(path, lambda title, text: told.append(text))
    assert told == [whats_new.NEWS[0]]                    # 第一次只說最新的一句


def test_only_what_is_new_since_last_time(tmp_path, monkeypatch):
    monkeypatch.setattr(whats_new, "NEWS", ("五", "四", "三", "二", "一"))
    assert whats_new.unseen("三") == ("五", "四") and whats_new.unseen("五") == () and whats_new.unseen("不在了") == ("五",)
    path, told = tmp_path / "seen.json", []
    path.write_text(json.dumps({"newest": "一"}), encoding="utf-8")
    whats_new.tell_once(str(path), lambda title, text: told.append(text))
    assert told == ["五\n四\n三\n其他的在「設定 → 版本與更新」。"]


def test_it_stays_silent_when_it_cannot_remember(tmp_path, monkeypatch):
    def refuse(*_a, **_k):
        raise OSError

    monkeypatch.setattr(whats_new, "atomic_write_json", refuse)
    told = []
    whats_new.tell_once(str(tmp_path / "seen.json"), lambda *said: told.append(said))
    assert told == []


def test_the_news_is_short_and_not_repeated():
    assert len(set(whats_new.NEWS)) == len(whats_new.NEWS) and all(len(line) <= 45 and line.endswith("。") for line in whats_new.NEWS)


def test_one_way_to_name_a_week():
    assert [week_name(n) for n in range(4)] == ["本週", "下週", "2 週後", "3 週後"]
