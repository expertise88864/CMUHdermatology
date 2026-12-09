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
    for col in ("#e53935", "#1e88e5", None):
        assert cardart.color_card(col, 62, 92, wild=col is None) is not None
    assert cardart.color_card(None, 62, 92, back=True) is not None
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
    monkeypatch.setattr(cardart, "draw_felt", lambda *a, **k: False)
    w = CardTableWindow(tk_root, game_id="pickred", records_path=str(tmp_path / "rec.json"), rng=random.Random(2))
    try:
        w.render()
        assert not _images(w.cv)
        assert any(w.cv.type(i) == "rectangle" for i in w.cv.find_all())
        assert any(kind == "hand" for *_xy, kind, _obj in w.hits)          # 照樣點得到手牌
    finally:
        w.close()
