"""共用配色：每一組實際會用到的文字與底色都要看得清楚。"""
import pytest

from cmuh_common import ui_theme as theme


@pytest.mark.parametrize("ink, fill", [
    (theme.INK, theme.SURFACE), (theme.INK, theme.WINDOW),
    (theme.MUTED, theme.SURFACE), (theme.MUTED, theme.WINDOW),
    (theme.FADED, theme.SURFACE), (theme.FADED, theme.SURFACE_PAST),
    (theme.LAMP, theme.BOARD), (theme.ON_BRAND, theme.BOARD), (theme.ON_BOARD_MUTED, theme.BOARD),
    (theme.FADED, theme.BOARD_OFF), (theme.STOPPED.ink, theme.BOARD_OFF), (theme.NEAR.ink, theme.BOARD_OFF),
    (theme.BRAND, theme.SURFACE), (theme.BRAND, theme.WINDOW), (theme.ON_BRAND, theme.BRAND),
    *((ink, theme.SURFACE) for ink in theme.SESSION_INK.values()),
    *((tone.ink, tone.fill or theme.SURFACE)
      for tone in (theme.STOPPED, theme.NEAR, theme.OFF, theme.NORMAL)),
])
def test_text_reaches_wcag_aa(ink, fill):
    assert theme.contrast(ink, fill) >= 4.5, (ink, fill, theme.contrast(ink, fill))


def test_contrast_matches_the_published_reference_values():
    assert theme.contrast("#000000", "#FFFFFF") == pytest.approx(21)
    assert theme.contrast("#767676", "#FFFFFF") == pytest.approx(4.54, abs=0.01)


def test_fonts_are_created_once_and_follow_the_scale(tk_root):
    fonts = theme.Fonts(tk_root, scale=1.0)
    assert fonts.get(14) is fonts.get(14)
    assert theme.Fonts(tk_root, scale=1.45).px(20) > fonts.px(20)
