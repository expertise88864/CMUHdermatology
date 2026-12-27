# -*- coding: utf-8 -*-
"""牌類遊戲高畫質牌面與牌桌(使用者 2026-12-09:牌面、桌面要更細緻)回歸測試。"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common import cardart  # noqa: E402


def test_every_poker_card_and_back_renders_with_shadow_margin():
    seen = set()
    for suit in range(4):
        for rank in range(1, 14):
            for w, h in ((62, 88), (30, 42)):                   # 一般大小、很小(牌七桌上、對手)
                img = cardart.poker(rank, suit, w, h)
                assert img is not None, cardart.last_error
                p = cardart.pad(w)
                assert img.size == (w + 2 * p, h + 2 * p) and img.mode == "RGBA"
                assert img.getchannel("A").getpixel((0, 0)) == 0          # 外框透明
                assert img.getpixel((p + w // 2, p + h // 2))[3] == 255     # 牌身不透明
            seen.add(img.tobytes())
    assert len(seen) == 52                                       # 每張牌都不一樣
    back = cardart.poker(None, None, 62, 88)
    assert back is not None and back.tobytes() not in seen
    assert cardart.poker(1, 3, 62, 88, glow=True).tobytes() != cardart.poker(1, 3, 62, 88).tobytes()


def test_red_and_black_suits_use_their_colors():
    def has(img, rgb):
        raw = img.tobytes()
        return any(abs(raw[i] - rgb[0]) < 40 and abs(raw[i + 1] - rgb[1]) < 40 and abs(raw[i + 2] - rgb[2]) < 40
                   and raw[i + 3] > 200 for i in range(0, len(raw), 4))
    assert has(cardart.poker(5, 2, 62, 88), (200, 16, 46))        # 紅心是紅的
    assert not has(cardart.poker(5, 3, 62, 88), (200, 16, 46))    # 黑桃沒有紅色


def test_color_cards_tiles_and_felt():
    cards = [cardart.color_card(c, f, 62, 92) for c, f in ((0, "7"), (3, "7"), (0, "禁"), (0, "轉"), (0, "+2"), (-1, "換色"), (-1, "換色+4"), (0, ""))]
    assert all(c is not None for c in cards), cardart.last_error
    assert len({c.tobytes() for c in cards}) == len(cards)       # 每一種都認得出來
    face, back = cardart.tile(46, 64), cardart.tile(46, 64, back=True)
    assert face is not None and back is not None and face.tobytes() != back.tobytes()
    f = cardart.felt(400, 260, "#1f5f3f")
    assert f is not None and f.size == (400, 260) and f.mode == "RGB"
    lo, hi = f.convert("L").getextrema()
    assert hi - lo > 20                                         # 有紋理、打光與桌緣,不是一片單色


def test_render_failure_returns_none(monkeypatch):
    monkeypatch.setattr(cardart, "_cache", {})
    monkeypatch.setattr(cardart, "_poker_face", lambda *a: 1 / 0)
    assert cardart.poker(3, 0, 62, 88) is None and "ZeroDivisionError" in (cardart.last_error or "")


def _images(cv):
    return [i for i in cv.find_all() if cv.type(i) == "image"]


def test_card_tables_draw_felt_and_card_images(tk_root, tmp_path):
    from cmuh_common.cards.ui import CardTableWindow
    from cmuh_common.tablegames.bridge_ui import BridgeWindow
    from cmuh_common.tablegames.colorcard_ui import ColorCardWindow
    from cmuh_common.tablegames.mahjong_ui import MahjongWindow
    rp = str(tmp_path / "rec.json")
    wins = [CardTableWindow(tk_root, game_id="bigtwo", records_path=rp, rng=random.Random(1)),
            BridgeWindow(tk_root, records_path=rp, rng=random.Random(1)),
            ColorCardWindow(tk_root, records_path=rp, rng=random.Random(1)),
            MahjongWindow(tk_root, records_path=rp, rng=random.Random(1))]
    try:
        for w in wins:
            w.render()
            imgs = _images(w.cv)
            assert len(imgs) > 13, type(w).__name__               # 牌桌 + 每張牌都是圖
            x1, y1, *_ = w.cv.bbox(imgs[0])
            assert x1 <= 0 and y1 <= 0                            # 第一張是鋪滿畫布的牌桌
    finally:
        for w in wins:
            w.close()


def test_card_table_falls_back_to_tk_when_art_fails(tk_root, tmp_path, monkeypatch):
    from cmuh_common.cards.ui import CardTableWindow
    monkeypatch.setattr(cardart, "draw_image", lambda *a, **k: False)
    monkeypatch.setattr(cardart, "draw_centred", lambda *a, **k: False)
    monkeypatch.setattr(cardart, "draw_felt", lambda *a, **k: False)
    w = CardTableWindow(tk_root, game_id="pickred", records_path=str(tmp_path / "rec.json"), rng=random.Random(2))
    try:
        w.render()
        assert not _images(w.cv)
        assert any(w.cv.type(i) == "rectangle" for i in w.cv.find_all())
        assert any(kind == "hand" for *_xy, kind, _obj in w.hits)          # 照樣點得到手牌
    finally:
        w.close()


def test_small_cards_show_rank_and_suit_in_the_exposed_top_strip():
    """外審第 1 輪:橋牌夢家直排時下一張只露出上緣 26/58.5,花色也要在那一段裡。"""
    w, h = 32, 58
    p = cardart.pad(w)
    strip = (p, p, p + w, p + int(h * .44))

    def top(r, s):
        return cardart.poker(r, s, w, h).crop(strip).tobytes()
    assert top(5, 2) != top(5, 1) and top(5, 0) != top(5, 3)   # 紅心／方塊、梅花／黑桃分得出來
    assert top(5, 2) != top(6, 2)                               # 數字也看得到


def test_photo_cache_never_drops_images_of_the_current_frame(tk_root):
    pc = cardart.PhotoCache(tk_root)
    pc.LIMIT = 5
    pc.new_frame()
    imgs = [cardart.poker(r, 0, 20 + r, 30 + r) for r in range(1, 9)]
    photos = [pc.get(i) for i in imgs]
    assert all(photos) and all(pc._photos[id(i)][1] is ph for i, ph in zip(imgs, photos, strict=True))
    pc.new_frame()
    pc.get(imgs[0])
    pc.get(cardart.poker(13, 1, 40, 60))                        # 超過上限:只清掉上一幀才用過的
    assert id(imgs[0]) in pc._photos and id(imgs[1]) not in pc._photos


def test_window_keeps_only_the_current_felt(tk_root, tmp_path):
    from cmuh_common.tablegames.bridge_ui import BridgeWindow
    w = BridgeWindow(tk_root, records_path=str(tmp_path / "rec.json"), rng=random.Random(3))
    try:
        for cw in range(600, 700, 10):                           # 拉視窗:每種寬度一張,但只留最新的
            assert cardart.draw_felt(w, cw, 500, w.BG)
            assert w._felt[0][:2] == (cw, 500)
        assert not any(k[0] == "felt" for k in cardart._cache)
    finally:
        w.close()


def test_every_mahjong_tile_has_its_own_face():
    """使用者 2026-12-09:麻將牌面也要細緻 —— 萬筒條、字牌、花牌 42 種都畫成完整牌面,彼此不同。"""
    seen = set()
    for t in range(42):
        for w, h in ((46, 64), (30, 42)):
            img = cardart.mahjong(t, w, h)
            assert img is not None, (t, cardart.last_error)
            p = cardart.pad(w)
            assert img.size == (w + 2 * p, h + 2 * p)
        seen.add(img.tobytes())
    assert len(seen) == 42
    blank = cardart.tile(30, 42).tobytes()
    assert blank not in seen                                     # 不是空白牌身


def test_mahjong_window_tiles_are_images_and_clickable(tk_root, tmp_path):
    from cmuh_common.tablegames.mahjong_ui import MahjongWindow
    w = MahjongWindow(tk_root, records_path=str(tmp_path / "rec.json"), rng=random.Random(4))
    try:
        w.render()
        texts = [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text"]
        assert not any(t in ("萬", "筒", "條") for t in texts)      # 牌面文字已經畫在圖裡
        assert len(_images(w.cv)) > 30
    finally:
        w.close()


def test_xiangqi_board_pieces_and_window(tk_root, tmp_path):
    """使用者 2026-12-09:象棋棋盤也要細緻 —— 木紋棋盤、木頭棋子、木頭桌面。"""
    b = cardart.xiangqi_board(58 * 1.5, 34 * 1.5)
    assert b is not None and b.size == (round(8 * 87 + 2 * 51), round(9 * 87 + 2 * 51))
    red, black = cardart.xiangqi_piece("帥", True, 50), cardart.xiangqi_piece("將", False, 50)
    assert red is not None and black is not None and red.tobytes() != black.tobytes()
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    w = XiangqiWindow(tk_root, records_path=str(tmp_path / "rec.json"), rng=random.Random(6))
    try:
        w.render()
        assert len(_images(w.cv)) >= 1 + 1 + 32                   # 桌面 + 棋盤 + 32 顆子
        i = next(k for k, p in enumerate(w.game.board) if p and (p > 0) == (w.human > 0))
        w.click_point(i)
        assert w.sel == i
    finally:
        w.close()


def test_missing_chinese_font_falls_back_instead_of_drawing_tofu(monkeypatch, tmp_path, tk_root):
    """外審第 1 輪:沒有中文字型時不能畫出一樣的方塊字,要退回 Tk 文字。"""
    monkeypatch.setattr(cardart, "_FONT_DIR", str(tmp_path))
    monkeypatch.setattr(cardart, "_cache", {})
    assert cardart.mahjong(0, 46, 64) is None and cardart.mahjong(1, 46, 64) is None   # 一萬、二萬
    assert cardart.mahjong(10, 46, 64) is not None                                     # 筒子不需要字型
    assert cardart.xiangqi_piece("帥", True, 50) is None
    assert cardart.xiangqi_board(58, 34) is None
    from cmuh_common.tablegames.mahjong_ui import MahjongWindow
    w = MahjongWindow(tk_root, records_path=str(tmp_path / "rec.json"), rng=random.Random(4))
    try:
        w.render()
        texts = [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text"]
        assert "萬" in texts or "條" in texts or "筒" in texts or any(t in "東南西北中發" for t in texts if t)
    finally:
        w.close()


def test_xiangqi_window_keeps_only_the_current_board(tk_root, tmp_path):
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    w = XiangqiWindow(tk_root, records_path=str(tmp_path / "rec.json"), rng=random.Random(6))
    try:
        for s in (1.0, 1.1, 1.2, 1.3):                            # 拉視窗:每次一張新的,但只留最新的
            w.s = s
            assert cardart.draw_xiangqi_board(w, 0, 0, 58 * s, 34 * s)
            assert w._xq_board[0][0] == round(58 * s, 2)
        assert not any(k[0] == "xqboard" for k in cardart._cache)
    finally:
        w.close()


def test_missing_font_never_builds_the_big_board_or_pieces(monkeypatch, tmp_path):
    """外審第 2 輪:沒有中文字型時,每次點擊都不能先畫一張大木紋圖再丟掉。"""
    monkeypatch.setattr(cardart, "_FONT_DIR", str(tmp_path))
    monkeypatch.setattr(cardart, "_cache", {})
    calls = []
    monkeypatch.setattr(cardart, "_wood", lambda *a, **k: calls.append(a) or 1 / 0)
    monkeypatch.setattr(cardart, "_frame", lambda *a, **k: calls.append(a) or 1 / 0)
    assert not cardart.has_cjk_font()
    for _ in range(3):
        assert cardart.xiangqi_board(87, 51) is None
        assert cardart.xiangqi_piece("帥", True, 50) is None
        assert cardart.mahjong(0, 46, 64) is None and cardart.mahjong(30, 46, 64) is None
    assert calls == []
