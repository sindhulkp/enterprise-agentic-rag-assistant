"""Light/dark theme CSS regression tests.

Bug: switching to Light changed only the app background; Streamlit's
own elements (sidebar, header, chat, inputs) kept dark-theme
near-white text and were unreadable. Both themes must style every
surface with their own palette.
"""
from rag.theme import THEMES, theme_css

REQUIRED_SELECTORS = [
    '[data-testid="stAppViewContainer"]',
    '[data-testid="stHeader"]',
    '[data-testid="stSidebar"]',
    '[data-testid="stChatMessage"]',
    '[data-testid="stChatInput"] textarea',
    '[data-testid="stMarkdownContainer"] p',
    '[data-testid="stCaptionContainer"]',
    '[data-testid="stExpander"] summary',
    '[data-testid="stFileUploaderDropzone"]',
    ".stTextInput input",
    ".stButton > button",
    'button[data-baseweb="tab"]',
    '[data-testid="stImage"] img',
]


def test_both_themes_style_every_surface():
    for name in ("light", "dark"):
        css = theme_css(name)
        for selector in REQUIRED_SELECTORS:
            assert selector in css, f"{name} theme missing {selector}"


def test_light_theme_uses_dark_text_on_light_surfaces():
    css = theme_css("light")
    light = THEMES["light"]
    assert f"background:{light['bg']} !important" in css
    assert f"color:{light['text']} !important" in css
    # Sidebar/header/chat/input must not keep dark panel colours.
    assert THEMES["dark"]["panel"] not in css
    assert THEMES["dark"]["bg"] not in css
    assert "color-scheme:light" in css


def test_dark_theme_uses_light_text_on_dark_surfaces():
    css = theme_css("dark")
    dark = THEMES["dark"]
    assert f"background:{dark['bg']} !important" in css
    assert f"color:{dark['text']} !important" in css
    assert THEMES["light"]["bg"] not in css
    assert "color-scheme:dark" in css


def test_unknown_theme_falls_back_to_dark():
    assert theme_css("sepia") == theme_css("dark")
