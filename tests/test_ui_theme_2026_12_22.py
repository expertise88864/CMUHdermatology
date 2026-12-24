"""共用配色：每一組實際會用到的文字與底色都要看得清楚。"""
from tkinter import font as tkfont

import pytest

from cmuh_common import ui_theme as theme


@pytest.mark.parametrize("ink, fill", [
    *((ink, fill) for ink in (theme.INK, theme.MUTED) for fill in (
        theme.SURFACE, theme.WINDOW, theme.HOVER, theme.SELECTED)),
    *((theme.FADED, fill) for fill in (theme.SURFACE, theme.WINDOW)),
    *((theme.LINK, fill) for fill in (theme.SURFACE, theme.WINDOW)),
    (theme.TODAY, theme.SURFACE), (theme.TODAY, theme.PICKED.fill), (theme.QUIET, theme.PICKED.fill),
    (theme.STOPPED.ink, theme.WINDOW), (theme.NEAR.ink, theme.WINDOW),
    # 點選的醫師可能同時是止掛或將滿
    (theme.STOPPED.ink, theme.PICKED.fill), (theme.NEAR.ink, theme.PICKED.fill),
    *((tone.ink, tone.fill or theme.SURFACE)
      for tone in (theme.STOPPED, theme.NEAR, theme.FULL_TAG, theme.LIMIT_TAG, theme.OFF, theme.NORMAL, theme.PICKED)),
])
def test_text_reaches_wcag_aa(ink, fill):
    assert theme.contrast(ink, fill) >= 4.5, (ink, fill, theme.contrast(ink, fill))


def test_contrast_matches_the_published_reference_values():
    assert theme.contrast("#000000", "#FFFFFF") == pytest.approx(21)
    assert theme.contrast("#767676", "#FFFFFF") == pytest.approx(4.54, abs=0.01)


def test_fonts_are_created_once_and_follow_the_scale(tk_root):
    fonts = theme.Fonts(tk_root, scale=1.0)
    font = fonts.get(14)
    assert font is fonts.get(14)
    assert font.measure("王小明") == font.measure("王小明") == tkfont.Font.measure(font, "王小明") > font.measure("王")
    assert theme.Fonts(tk_root, scale=1.45).px(20) > fonts.px(20)
