# -*- coding: utf-8 -*-
"""戀愛遊戲圖檔:不進線上更新、所有版本共用一份、第一次打開遊戲才下載(使用者 2026-12-29)。"""
import base64
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from cmuh_common.romance import asset_index, assets, cg_pack, paint, photos, portrait  # noqa: E402


def _entry(data):
    return len(data), hashlib.sha256(data).hexdigest()


@pytest.fixture()
def store(tmp_path, monkeypatch):
    """一個還沒下載任何圖的程式資料夾,索引換成 4 張小檔。"""
    files = {f"cg/{n}": f"image-{n}".encode() * 5 for n in ("gu1_x", "s2_a", "bg_room", "ph_bai_work")}
    monkeypatch.setattr(assets, "INDEX", {k: _entry(v) for k, v in files.items()})
    monkeypatch.setattr(assets, "store_dir", lambda: str(tmp_path / "assets" / "romance"))
    monkeypatch.setattr(assets, "_dirs", lambda: (assets.store_dir(),))
    for name in ("_have", "asked"):
        monkeypatch.setattr(assets, name, set())
    monkeypatch.setattr(assets, "_wanted", [])
    monkeypatch.setattr(assets, "_ok", {})
    return files


def _load_script(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "scripts", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── 更新量 ──
def test_index_matches_the_files_and_pictures_stay_out_of_the_update():
    assert _load_script("romance_assets").main(["x", "--check"]) == 0
    assert len(asset_index.INDEX) == 394
    entries = _load_script("sync_manifest").collect_entries("test")
    size = sum(os.path.getsize(os.path.join(ROOT, e["local_filename"])) for e in entries)
    assert not [e for e in entries if e["remote_path"].endswith(".webp")]
    # 圖片在上一行擋；總量只防意外變大。9 MB 的上限在加入診斷碼資料（2 MB）後用完，2026-12-24 改成 10 MB；
    # 使用者 2026-12-27 同意放寬到 12 MB（每台電腦只下載有改的檔）
    assert size < 12_000_000, f"線上更新又變大了:{size / 1e6:.1f} MB(以前含圖片約 46 MB)"


#: 各部分各自的上限（位元組）：總量快滿時，看得出是哪一部分變大。改大之前先看能不能縮
_PARTS = (("診斷資料", 1_500_000, ("/dxcodes/packed",)), ("診斷規則", 1_500_000, ("/dxcodes/",)),
          ("休閒", 3_000_000, ("/romance/", "/desk_pet/", "/tablegames/", "/cards/", "/minesweeper/", "/gomoku/", "/game_", "/cardart", "/card_figures", "/leisure", "/fun_events")),
          ("排班", 1_800_000, ("/roster/", "/scheduler.py")), ("其他", 5_000_000, ("",)))


def test_no_part_of_the_update_grows_unnoticed():
    sizes = dict.fromkeys((name for name, _limit, _where in _PARTS), 0)
    for entry in _load_script("sync_manifest").collect_entries("test"):
        path = "/" + entry["remote_path"]
        sizes[next(name for name, _limit, where in _PARTS if any(part in path for part in where))] += os.path.getsize(os.path.join(ROOT, entry["local_filename"]))
    assert all(sizes.values())
    assert not {name: sizes[name] for name, limit, _where in _PARTS if sizes[name] > limit}


def test_github_zip_leaves_the_pictures_out_but_keeps_every_shipped_file(tmp_path):
    if shutil.which("git") is None or not os.path.exists(os.path.join(ROOT, ".git")):
        pytest.skip("不是 git 工作副本")
    out = tmp_path / "a.zip"
    # --worktree-attributes:用工作目錄的 .gitattributes,提交前也測得到
    subprocess.run(["git", "archive", "--worktree-attributes", "--format=zip", "-o", str(out), "HEAD"], cwd=ROOT, check=True)
    names = set(zipfile.ZipFile(out).namelist())
    assert not [n for n in names if n.startswith("assets/romance/")]
    assert "assets/cmuh_app.ico" in names
    manifest = json.loads(zipfile.ZipFile(out).read("manifest.json"))
    assert {e["remote_path"] for e in manifest["files"]} <= names


# ── 讀取 ──
def test_missing_picture_is_queued_and_damaged_file_is_thrown_away(store):
    assert assets.load("cg/s2_a") is None and assets._wanted == ["cg/s2_a"] and assets.asked == {"cg/s2_a"}
    assert assets.progress() == (0, 4)
    assert assets._store("cg/s2_a", store["cg/s2_a"]) and assets.load("cg/s2_a") == store["cg/s2_a"]
    assert assets.progress() == (1, 4)
    p = os.path.join(assets.store_dir(), "cg", "s2_a.webp")
    with open(p, "wb") as f:
        f.write(b"x" * len(store["cg/s2_a"]))                     # 大小一樣、內容壞掉
    os.utime(p, (1, 1))
    assert assets.load("cg/s2_a") is None and not os.path.exists(p)
    assert assets.progress() == (0, 4)
    assert not assets._store("cg/s2_a", b"wrong") and not os.path.exists(p)


def test_photo_falls_back_to_one_that_is_already_here(monkeypatch):
    here = {"ph_bai_off"}
    monkeypatch.setattr(cg_pack, "ready", lambda n: n in here)
    assert photos.photo_name("bai", "f", "blush", "clinic") == "ph_bai_off"
    here.add("ph_bai_blush")
    assert photos.photo_name("bai", "f", "blush", "clinic") == "ph_bai_blush"
    here.clear()
    assert photos.photo_name("bai", "f", "blush", "clinic") == "ph_bai_blush"     # 都沒到:回想要的那張


def test_portrait_and_scene_draw_something_before_the_download(monkeypatch):
    from cmuh_common.romance import art_pack
    monkeypatch.setattr(art_pack, "ready", lambda n: False)
    monkeypatch.setattr(art_pack, "load", lambda n: None)
    assert portrait.art_image("bai", "f", "smile") is None
    real = cg_pack.load
    monkeypatch.setattr(cg_pack, "ready", lambda n: False)
    monkeypatch.setattr(cg_pack, "load", lambda n: None)
    plain = paint.scene_image("clinic", 1.0)
    assert plain is not None
    monkeypatch.setattr(cg_pack, "ready", lambda n: True)
    monkeypatch.setattr(cg_pack, "load", real)
    painted = paint.scene_image("clinic", 1.0)                     # 圖到了就換,不會拿到先前快取的簡化畫面
    assert painted[0].tobytes() != plain[0].tobytes()


# ── 舊版搬移 ──
def _old_pack(tree, key, data):
    kind, name = key.split("/")
    d = os.path.join(tree, "cmuh_common", "romance", kind + "_pack")
    os.makedirs(d, exist_ok=True)
    b = base64.b64encode(data).decode()
    rows = "\n".join(f'    "{b[i:i + 96]}"' for i in range(0, len(b), 96))
    with open(os.path.join(d, name + ".py"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f'# -*- coding: utf-8 -*-\n"""x"""\nDATA = (\n{rows}\n)\n')


def test_pictures_from_the_old_version_are_moved_not_downloaded(store, tmp_path, monkeypatch):
    from cmuh_common import paths
    monkeypatch.setattr(paths, "get_app_dir", lambda: str(tmp_path))
    old = tmp_path / "versions" / "2026.12.10.19" / "src"
    _old_pack(str(old), "cg/s2_a", store["cg/s2_a"])
    _old_pack(str(tmp_path / "src"), "cg/bg_room", store["cg/bg_room"])
    _old_pack(str(old), "cg/gu1_x", b"another picture")            # 內容跟索引不同:不採用
    assert assets.migrate_legacy() == 2
    assert assets.load("cg/s2_a") == store["cg/s2_a"] and not assets.has("cg/gu1_x")
    assert (old / "cmuh_common" / "romance" / "cg_pack" / "s2_a.py").exists()   # 舊版本可能還在用,不動


def test_new_version_folders_no_longer_carry_the_old_pictures(tmp_path):
    from cmuh_common import updater
    src = tmp_path / "src"
    _old_pack(str(src), "cg/s2_a", b"z")
    pack = src / "cmuh_common" / "romance" / "cg_pack"
    (pack / "__init__.py").write_text("", encoding="utf-8")
    (src / "cmuh_common" / "art_pack").mkdir()                     # 別處同名資料夾不受影響
    (src / "cmuh_common" / "art_pack" / "keep.py").write_text("", encoding="utf-8")
    (src / "cmuh_common" / "__pycache__").mkdir()
    shutil.copytree(src, tmp_path / "new", ignore=updater._ignore_for_copy)
    new = tmp_path / "new" / "cmuh_common"
    assert os.listdir(new / "romance" / "cg_pack") == ["__init__.py"]
    assert (new / "art_pack" / "keep.py").exists() and not (new / "__pycache__").exists()


# ── 背景下載 ──
def _wait(cond, seconds=30.0):
    """等到成立為止。沒事做的執行緒會先休息 5 秒才收工，所以上限要比 5 秒長很多。"""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture()
def no_migrate(monkeypatch):
    monkeypatch.setattr(assets, "migrate_legacy", lambda: 0)


def test_nothing_is_downloaded_until_somebody_opens_the_game(store, no_migrate, monkeypatch):
    """使用者 2026-12-29：沒有人玩的電腦不要下載；打開才抓，關掉就停，下次接著抓。"""
    got, gate = [], threading.Event()

    def fetch(k):
        got.append(k)
        gate.wait(5)
        return store[k]
    monkeypatch.setattr(assets, "WORKERS", 1)
    d = assets.Downloader(fetch=fetch)
    assets.want("cg/gu1_x")
    time.sleep(0.05)
    assert got == [] and not d._threads                            # 只是缺圖：什麼都不做
    d.boost("window")
    assert _wait(lambda: got == ["cg/gu1_x"])                      # 畫面正要用的先抓
    d.boost("window", False)
    gate.set()
    assert _wait(lambda: not d._threads) and got == ["cg/gu1_x"]   # 手上這張抓完就收工
    d.boost("window")
    assert _wait(lambda: not assets.missing() and not d._threads)  # 再打開：接著抓，抓完收工
    assert sorted(got) == sorted(store)


def test_a_broken_picture_is_fetched_again_after_all_were_done(store, no_migrate, monkeypatch):
    d = assets.Downloader(fetch=lambda k: store[k])
    monkeypatch.setattr(assets, "_downloader", d)
    d.boost("window")
    assert _wait(lambda: not assets.missing() and not d._threads)
    with open(assets._file("cg/s2_a"), "r+b") as f:
        f.write(b"X")
    assert assets.load("cg/s2_a") is None
    assert _wait(lambda: assets.load("cg/s2_a") == store["cg/s2_a"])
    d.stop()


def test_a_worker_about_to_leave_notices_a_picture_that_just_broke(store, no_migrate, monkeypatch):
    """執行緒剛查完「都有了」、還沒收工的那一下發現有一張壞了：不可以收工。"""
    d = assets.Downloader(fetch=lambda k: store[k])
    monkeypatch.setattr(assets, "_downloader", d)
    monkeypatch.setattr(d, "start", lambda: None)
    d.boost("window")
    d._threads[0] = object()
    monkeypatch.setattr(assets, "missing", lambda: assets.want("cg/s2_a") or [])      # 查完的同時，視窗發現壞了
    assert not d._leave(0) and 0 in d._threads
    monkeypatch.setattr(assets, "missing", lambda: [])
    assert d._leave(0) and not d._threads


def test_the_main_program_does_not_download_pictures():
    with open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8") as f:
        assert "romance" not in f.read()


def test_one_unavailable_picture_does_not_block_the_rest(store, no_migrate):
    """外審第 1 輪:排最前面的那張一直 404,其他的照樣抓完。"""
    def fetch(k):
        if k == "cg/bg_room":
            raise OSError("404")
        return store[k]
    d = assets.Downloader(fetch=fetch)
    assets.want("cg/bg_room")
    results = [d.step() for _ in range(4)]
    assert results == [False, True, True, True] and assets.missing() == ["cg/bg_room"]
    assert not d.resting and d.stuck and not d.step()              # 剩下這張晚點再試
    d._defer.clear()
    assert not d.stuck and d._next() == "cg/bg_room"


def test_bad_network_rests_and_opening_the_game_retries(store, monkeypatch):
    def fail(_k):
        raise OSError("no route")
    d = assets.Downloader(fetch=fail)
    monkeypatch.setattr(d, "start", lambda: None)
    monkeypatch.setattr(assets, "FAIL_LIMIT", len(store))          # 只有 4 張圖可以試
    for _ in range(assets.FAIL_LIMIT):
        assert not d.step()
    assert d.resting
    d.boost("window")
    assert not d.resting and d.boosted
    d.fetch = lambda _k: b"<html>blocked</html>"                   # 防火牆的攔截頁:不存檔
    assert not d.step() and assets.progress()[0] == 0
    assert not [f for _r, _d, fs in os.walk(assets.store_dir()) for f in fs]


# ── 畫面 ──
@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """測試裡的視窗不可以真的上網抓圖。"""
    def nothing(_self, key):
        raise OSError("tests do not download")
    monkeypatch.setattr(assets.Downloader, "_http", nothing)
    monkeypatch.setattr(assets, "_downloader", None)
    yield
    if assets._downloader is not None:
        assets._downloader.stop()


def test_window_shows_progress_and_swaps_the_picture_in(tk_root, tmp_path, monkeypatch):
    from cmuh_common.romance import engine, ui
    real_has, real_load, hidden = assets.has, assets.load, set(assets.INDEX)
    monkeypatch.setattr(assets, "_have", set())
    monkeypatch.setattr(assets, "has", lambda k: k not in hidden and real_has(k))
    monkeypatch.setattr(assets, "load", lambda k: assets.want(k) if k in hidden else real_load(k))
    monkeypatch.setattr(assets.Downloader, "start", lambda _self: None)
    w = ui.RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        w._start(engine.Story(engine.Profile(name="測試", me="f", li="m", route="bai")))
        w._watch_assets()
        assert "圖片下載中 0%（0／394 張）" in w._foot_text.cget("text")
        s = w.story
        ci, pi = next((c, p) for c, ch in enumerate(s.mod.CHAPTERS) for p, n in enumerate(ch)
                      if n[0] in ("n", "s") and isinstance(n[-1], dict) and n[-1].get("cg"))
        s.ch, s.pos = ci, pi
        w.render()
        w._finish_typing(quiet=True)
        cg = s.view().cg
        key = "cg/" + cg_pack.resolve(cg, "m")
        assert w._cg_drawn is None and key in w._layer_missing["cg"]
        before = (s.ch, s.pos)
        hidden.clear()
        w._watch_assets()
        assert w._cg_drawn == key[3:] and w._typing is None and (s.ch, s.pos) == before
        assert w._foot_text.cget("text") == ui.FOOT_HELP and not w.cv.find_withtag("veil")
    finally:
        w.close()


def _hide_all(monkeypatch):
    """磁碟上有圖,但裝作全部還沒下載;回傳「還沒到」的集合(從裡面拿掉就是到了)。"""
    real_has, real_load, hidden = assets.has, assets.load, set(assets.INDEX)
    monkeypatch.setattr(assets, "_have", set())
    monkeypatch.setattr(assets, "has", lambda k: k not in hidden and real_has(k))
    monkeypatch.setattr(assets, "load", lambda k: assets.want(k) if k in hidden else real_load(k))
    return hidden


def _say_window(tk_root, tmp_path, speaker="bai"):
    """停在第二季第一句由這個人說、下一句同場景的台詞。"""
    from cmuh_common.romance import engine, ui
    w = ui.RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    w._start(engine.Story(engine.Profile(name="測試", me="f", li="m", route=engine.SEASON2)))
    s = w.story
    for _ in range(60):
        v = s.view()
        if v.kind == "say" and v.speaker == speaker and not v.cg:
            break
        s.choose(v.options[0][0]) if v.kind == "choice" else s.advance()
    assert s.view().speaker == speaker
    w._bg_drawn = None
    w.render()
    return w


def test_picture_arriving_keeps_typing_and_auto_play(tk_root, tmp_path, monkeypatch):
    """外審第 1 輪:圖到了不可以重打字,也不可以讓自動播放停住。"""
    hidden = _hide_all(monkeypatch)
    w = _say_window(tk_root, tmp_path)
    try:
        w._auto = True
        t = w._typing
        t["acc"], t["n"] = 3.0, 3
        hidden.clear()
        w._watch_assets()
        assert w._typing is not None and w._typing["n"] == 3 and not w._waiting
        assert w.cv.itemcget(w._typing["item"], "text") == t["text"][:3]
        w._finish_typing()
        hidden.update(assets.INDEX)
        monkeypatch.setattr(assets, "_have", set())
        w._layer_missing["char"] = {"cg/ph_bai_work"}
        hidden.clear()
        asked = []
        monkeypatch.setattr(w, "_later", lambda ms, fn: asked.append(ms))
        w._watch_assets()
        assert w._typing is None and any(ms >= 900 for ms in asked)      # 自動播放重新排程了
    finally:
        w.close()


def test_esc_after_a_partial_arrival_stops_the_fast_download(tk_root, tmp_path, monkeypatch):
    """外審第 2 輪:只到了一張就按 Esc,不可以留下沒取消的計時器再去催下載。"""
    hidden = _hide_all(monkeypatch)
    w = _say_window(tk_root, tmp_path)
    job = assets.Downloader()
    monkeypatch.setattr(job, "start", lambda: None)                # 只看有沒有被催
    monkeypatch.setattr(assets, "_downloader", job)
    live = {}
    real_after, real_cancel = w.win.after, w.win.after_cancel

    def after(ms, fn=None, *a):
        i = real_after(ms, fn, *a)
        if fn == w._watch_assets:
            live[i] = fn
        return i
    monkeypatch.setattr(w.win, "after", after)
    monkeypatch.setattr(w.win, "after_cancel", lambda i: (live.pop(i, None), real_cancel(i)))
    try:
        w._watch_assets()
        assert job.boosted and len(live) == 1
        hidden.discard(next(iter(w._layer_missing["bg"])))         # 只有背景到了
        w._watch_assets()
        assert w._waiting and len(live) == 1
        w.hide()
        assert not job.boosted and not live
        w._watch_assets()                                          # 就算有漏網的計時器也不催
        assert not job.boosted and not live
        w.present()
        assert job.boosted
    finally:
        w.close()


def test_background_and_portrait_arrive_after_moving_on(tk_root, tmp_path, monkeypatch):
    """外審第 1 輪:背景、人物沒重畫的下一句,也要記得它們還缺圖。"""
    hidden = _hide_all(monkeypatch)
    w = _say_window(tk_root, tmp_path)
    try:
        bg, char = set(w._layer_missing["bg"]), set(w._layer_missing["char"])
        assert bg == {f"cg/bg_{w._bg_drawn}"} and char
        w.render()                                                 # 同場景、同一個人:兩層都沒重畫
        assert w._layer_missing["bg"] == bg and w._layer_missing["char"] == char
        hidden.clear()
        w._ui_hidden = True
        w._watch_assets()
        assert w._waiting                                          # 使用者正在看圖(藏起對話框):先不換
        w._ui_hidden = False
        w._watch_assets()
        assert not w._waiting
    finally:
        w.close()


def _words(w):
    return " ".join(w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text")


def _bar(w):
    x1, _y1, x2, _y2 = w.cv.coords("bar")
    return round((x2 - x1) / w.k)


def test_first_opening_shows_what_is_happening_and_how_far(tk_root, tmp_path, monkeypatch):
    """使用者 2026-12-29：要有提示和進度條，讓人清楚知道狀況。"""
    from cmuh_common.romance import ui
    hidden = _hide_all(monkeypatch)
    monkeypatch.setattr(assets.Downloader, "start", lambda _self: None)
    clock = [100.0]
    monkeypatch.setattr(ui.time, "monotonic", lambda: clock[0])
    w = ui.RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        assert "第一次打開，先下載遊戲圖片" in _words(w) and "0.0／" in _words(w) and "0%" in _words(w) and "正在連線" in _words(w)
        assert "關掉視窗會暫停" in _words(w) and assets.downloader().boosted and _bar(w) == 0
        for key in sorted(hidden)[:197]:
            hidden.discard(key)
        clock[0] += 5
        w._watch_assets()
        have, total = assets.amount()
        assert f"{have * 100 // total}%" in _words(w) and "大約還要" in _words(w)
        assert abs(_bar(w) - (ui.W - 2 * ui.BAR_X) * have / total) <= 1
        hidden.clear()
        w._watch_assets()                                          # 到齊：自己進主畫面
        assert w._loading is None and "十五位同事" in _words(w) and w._asset_job is None
        assert w._foot_text.cget("text") == ui.FOOT_HELP
    finally:
        w.close()


def test_play_first_try_again_and_pause(tk_root, tmp_path, monkeypatch):
    from cmuh_common.romance import ui
    _hide_all(monkeypatch)
    monkeypatch.setattr(assets.Downloader, "start", lambda _self: None)
    w = ui.RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    job = assets.downloader()
    try:
        w.hide()
        assert not job.boosted                                     # Esc：暫停
        w.present()
        assert job.boosted and w._loading is not None
        job.until_backoff = assets.time.monotonic() + 99
        w._watch_assets()
        assert "暫時抓不到" in _words(w) and "已停止" in _words(w)
        w._buttons[0][4]()                                         # 再試一次
        assert not job.resting and "只要下載一次" in _words(w)
        w._buttons[0][4]()                                         # 先玩
        assert w._loading is None and "十五位同事" in _words(w) and job.boosted
        assert "圖片下載中" in w._foot_text.cget("text")
    finally:
        w.close()


def test_continuing_a_story_waits_for_the_pictures_first(tk_root, tmp_path, monkeypatch):
    from cmuh_common.romance import ui
    hidden = _hide_all(monkeypatch)
    monkeypatch.setattr(assets.Downloader, "start", lambda _self: None)
    w = ui.RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    opened = []
    monkeypatch.setattr(w, "open_slot", lambda n: (opened.append(n), w._reset_screen()))
    try:
        w.switch_to("romance:3")
        assert opened == [] and w._loading is not None
        hidden.clear()
        w._watch_assets()
        assert opened == [3]
    finally:
        w.close()


def test_a_few_new_pictures_do_not_hold_the_game_up(tk_root, tmp_path, monkeypatch):
    from cmuh_common.romance import ui
    hidden = _hide_all(monkeypatch)
    for key in sorted(hidden)[5:]:
        hidden.discard(key)
    monkeypatch.setattr(assets.Downloader, "start", lambda _self: None)
    w = ui.RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        assert w._loading is None and "圖片下載中 99%" in w._foot_text.cget("text")
    finally:
        w.close()


def test_asking_what_is_missing_does_not_open_hundreds_of_files(store, monkeypatch):
    """還沒下載的電腦：只列資料夾，不一張一張問；下載到一半的也算得對。"""
    asked = []
    real = assets.has
    monkeypatch.setattr(assets, "has", lambda k: asked.append(k) or real(k))
    assert len(assets.missing()) == 4 and asked == []
    assert assets._store("cg/s2_a", store["cg/s2_a"]) is not False
    assets._have.clear()
    assert sorted(assets.missing()) == sorted(set(store) - {"cg/s2_a"}) and asked == ["cg/s2_a"]


def test_leisure_page_says_beforehand_that_there_is_a_download(monkeypatch):
    from cmuh_common import leisure_tab
    assert leisure_tab._to_download() == 0
    monkeypatch.setattr(assets, "_have", set())
    monkeypatch.setattr(assets, "has", lambda _k: False)
    assert leisure_tab._to_download() in range(20, 40)
