# -*- coding: utf-8 -*-
"""休閒模式「我的戰績」(使用者 2026-12-08:各遊戲分開記幾勝幾負，存在本機)回歸測試。"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common import game_records  # noqa: E402


def _conf(tmp_path):
    return lambda name: str(tmp_path / name)


def test_rows_from_each_games_own_files(tmp_path):
    (tmp_path / "minesweeper_stats.json").write_text(json.dumps(
        {"played": 10, "won": 7, "best": {"classic|beginner|ng": [{"secs": 9.5, "date": "2026-12-01"}]},
         "daily": {"2026-12-01": 80.0}}), encoding="utf-8")
    (tmp_path / "gomoku_stats.json").write_text(json.dumps(
        {"vs": {"hard|free": {"win": 2, "loss": 5, "draw": 1, "streak": 0, "best_streak": 2},
                "hard|exact": {"win": 1, "loss": 0, "draw": 0, "streak": 1, "best_streak": 1},
                "easy|free": {"win": 4, "loss": 0, "draw": 0}}, "two_player": 3}), encoding="utf-8")
    (tmp_path / "romance_save.json").write_text(json.dumps({"endings": ["sweet", "true", "bogus", {}]}),
                                                encoding="utf-8")
    rows = {r["game"]: r for r in game_records.rows(_conf(tmp_path))}
    ms = rows["踩地雷"]
    assert (ms["played"], ms["win"], ms["loss"], ms["rate"]) == (10, 7, 3, "70%")
    hard = rows["五子棋．電腦困難"]
    assert (hard["win"], hard["loss"], hard["draw"], hard["played"]) == (3, 5, 1, 9)   # 兩種規則加總
    assert "最多 2 連勝" in hard["note"]
    assert rows["五子棋．電腦簡單"]["win"] == 4 and rows["五子棋．電腦普通"]["played"] == 0
    assert rows["五子棋．兩人對下"]["played"] == 3
    from cmuh_common.romance import engine as romance_engine
    assert rows["戀愛遊戲《白袍之下》"]["note"] == f"結局收集 2/{romance_engine.ALL_ENDING_COUNT}"
    assert rows["戀愛遊戲《白袍之下》"]["played"] == "—"          # 外審:結局數不是局數


def test_missing_and_broken_files_do_not_crash(tmp_path):
    rows = game_records.rows(_conf(tmp_path))                  # 都還沒玩過
    assert rows[0]["game"] == "踩地雷" and rows[0]["played"] == 0 and rows[0]["rate"] == "—"
    (tmp_path / "gomoku_stats.json").write_text("{壞掉", encoding="utf-8")
    (tmp_path / "minesweeper_stats.json").write_text(json.dumps({"played": "x", "won": -3}), encoding="utf-8")
    (tmp_path / "romance_save.json").write_text(json.dumps({"endings": 1}), encoding="utf-8")   # 外審
    rows = game_records.rows(_conf(tmp_path))
    assert rows[0]["played"] == 0
    from cmuh_common.romance import engine as romance_engine
    assert next(r for r in rows if r["game"].startswith("戀愛"))["note"] == f"結局收集 0/{romance_engine.ALL_ENDING_COUNT}"


def test_generic_record_for_new_games(tmp_path, monkeypatch):
    monkeypatch.setattr(game_records, "GENERIC_GAMES", {"bigtwo": "大老二"})
    p = str(tmp_path / game_records.GENERIC_FILE)
    assert game_records.record(p, "bigtwo", "win") and game_records.record(p, "bigtwo", "loss")
    assert game_records.record(p, "bigtwo", "win")
    assert not game_records.record(p, "unknown", "win") and not game_records.record(p, "bigtwo", "bogus")
    row = next(r for r in game_records.rows(_conf(tmp_path)) if r["game"] == "大老二")
    assert (row["win"], row["loss"], row["played"], row["rate"]) == (2, 1, 3, "67%")


def test_records_dialog_from_leisure_tab(tk_root, tmp_path, monkeypatch):
    from tkinter import ttk

    from cmuh_common import leisure_tab, paths
    monkeypatch.setattr(paths, "get_conf_path", _conf(tmp_path))
    frame = ttk.Frame(tk_root)
    leisure_tab.build_leisure_tab(frame, pet_var=None, on_pet_toggle=lambda: None, pet_available=False,
                                  open_minesweeper=lambda: None)

    def walk(w):
        for c in w.winfo_children():
            yield c
            yield from walk(c)
    btn = next(b for b in walk(frame) if isinstance(b, ttk.Button) and b.cget("text") == "我的戰績")
    import tkinter as tk
    btn.invoke()
    new = [c for c in walk(frame) if isinstance(c, tk.Toplevel)]
    assert len(new) == 1 and new[0].title() == "我的戰績"
    tree = next(c for c in walk(new[0]) if isinstance(c, ttk.Treeview))
    assert len(tree.get_children()) >= 5
    new[0].destroy()
    frame.destroy()
