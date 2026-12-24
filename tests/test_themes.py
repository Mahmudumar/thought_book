import pytest
from PySide6.QtCore import QSettings

from scripts import themes
from test_vault_safety import app, make  # noqa: F401


def contrast(a, b):
    def light(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
        return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
    hi, lo = sorted((light(a), light(b)), reverse=True)
    return (hi + .05) / (lo + .05)


@pytest.mark.parametrize("p", [themes.DARK, themes.LIGHT])
def test_text_is_readable(p):
    pairs = [("text", k) for k in ("bg", "side", "surface", "soft", "banner")]
    pairs += [("muted", "bg"), ("muted", "side"), ("on_accent", "accent"),
              ("danger", "surface")]
    for fg, bg in pairs:
        assert contrast(p[fg], p[bg]) >= 4.5, (fg, bg)


def test_old_theme_choice_is_kept(app):
    make()
    QSettings("BM", "BMTB").setValue("ui/light", True)
    window, _ = app()
    assert window.theme_mode == "light" and window.light
