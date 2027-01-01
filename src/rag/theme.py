"""Light/dark theme palettes and CSS for the Streamlit UI.

Author: Sindhuja Lakkapally
"""
from __future__ import annotations


THEMES = {
    "dark": dict(bg="#0b1220", panel="#111c30", panel2="#16233a",
                 border="#1e3a52", text="#e5edf7", muted="#9fb6cc",
                 hero1="#0f2233", hero2="#12314a", accent="#38bdf8",
                 btn="#16233a", btn_hover="#1e3a52",
                 chat_user="#16233a", chat_asst="#0f1a2c",
                 success="#4ade80", warn="#fbbf24", scheme="dark"),
    "light": dict(bg="#f6f8fb", panel="#ffffff", panel2="#eef3f9",
                  border="#c9d6e4", text="#14202e", muted="#4d5f72",
                  hero1="#e8f1fa", hero2="#dbeafe", accent="#0369a1",
                  btn="#ffffff", btn_hover="#e3edf7",
                  chat_user="#e8f1fa", chat_asst="#ffffff",
                  success="#15803d", warn="#b45309", scheme="light"),
}


def theme_css(theme: str) -> str:
    """Full CSS for one theme.

    The Streamlit base theme in .streamlit/config.toml is dark, so
    every element Streamlit styles itself (sidebar, header, chat,
    inputs, buttons, expanders, tabs, captions) must be overridden
    here, otherwise light mode keeps near-white dark-theme text on a
    light background.
    """
    t = THEMES.get(theme, THEMES["dark"])
    return f"""
<style>
:root {{color-scheme:{t['scheme']};}}
.stApp, [data-testid="stAppViewContainer"],
[data-testid="stMain"], .main {{
  background:{t['bg']} !important; color:{t['text']} !important;}}
[data-testid="stHeader"], [data-testid="stToolbar"],
[data-testid="stDecoration"] {{
  background:{t['bg']} !important; color:{t['text']} !important;}}
[data-testid="stHeader"] *, [data-testid="stToolbar"] * {{
  color:{t['text']} !important; fill:{t['text']} !important;}}
[data-testid="stBottom"], [data-testid="stBottomBlockContainer"] {{
  background:{t['bg']} !important;}}
.block-container {{padding-top:1.1rem; max-width:1100px;}}

/* All rendered text */
[data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4,
[data-testid="stMarkdownContainer"] strong,
[data-testid="stMarkdownContainer"] em,
[data-testid="stText"], [data-testid="stWidgetLabel"],
[data-testid="stWidgetLabel"] p, label, label p {{
  color:{t['text']} !important;}}
[data-testid="stMarkdownContainer"] a {{color:{t['accent']} !important;}}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p,
small {{color:{t['muted']} !important;}}
hr, [data-testid="stDivider"] {{border-color:{t['border']} !important;}}

/* Sidebar */
[data-testid="stSidebar"], [data-testid="stSidebarContent"],
[data-testid="stSidebar"] > div:first-child {{
  background:{t['panel']} !important; color:{t['text']} !important;
  border-right:1px solid {t['border']};}}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] label, [data-testid="stSidebar"] label p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {{
  color:{t['text']} !important;}}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{
  color:{t['muted']} !important;}}
[data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarCollapseButton"] {{
  background:{t['panel']} !important; color:{t['text']} !important;}}

/* Chat */
[data-testid="stChatMessage"] {{
  background:{t['chat_asst']} !important;
  border:none; border-radius:14px; padding:.55rem .8rem;
  color:{t['text']} !important;}}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
  background:{t['chat_user']} !important;}}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p,
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] li {{
  color:{t['text']} !important;}}
[data-testid="stChatInput"], [data-testid="stChatInput"] > div {{
  background:{t['panel']} !important;
  border:1px solid {t['border']} !important; border-radius:14px;}}
[data-testid="stChatInput"] textarea {{
  background:{t['panel']} !important; color:{t['text']} !important;
  min-height:56px !important; font-size:1rem !important;
  padding:.8rem .6rem !important;}}
[data-testid="stChatInput"] textarea::placeholder {{
  color:{t['muted']} !important;}}
[data-testid="stChatInput"] button {{
  background:{t['btn']} !important; color:{t['text']} !important;}}

/* Inputs and widgets */
.stTextInput input, .stTextArea textarea, .stNumberInput input,
[data-baseweb="input"], [data-baseweb="input"] input,
[data-baseweb="textarea"], [data-baseweb="textarea"] textarea,
[data-baseweb="select"] > div {{
  background:{t['panel']} !important; color:{t['text']} !important;
  border-color:{t['border']} !important;}}
input::placeholder, textarea::placeholder {{
  color:{t['muted']} !important;}}
[data-testid="stRadio"] label, [data-testid="stCheckbox"] label,
[data-testid="stRadio"] label p, [data-testid="stCheckbox"] label p {{
  color:{t['text']} !important;}}
[data-testid="stFileUploaderDropzone"] {{
  background:{t['panel2']} !important; color:{t['text']} !important;
  border:1px dashed {t['border']} !important;}}
[data-testid="stFileUploaderDropzone"] * {{color:{t['text']} !important;}}
[data-testid="stFileUploader"] small {{color:{t['muted']} !important;}}

/* Buttons */
.stButton > button, .stDownloadButton > button,
[data-testid="stBaseButton-secondary"],
[data-testid="stBaseButton-tertiary"] {{
  background:{t['btn']} !important; color:{t['text']} !important;
  border:1px solid {t['border']} !important; min-height:44px;}}
.stButton > button:hover, .stDownloadButton > button:hover {{
  background:{t['btn_hover']} !important; color:{t['text']} !important;
  border-color:{t['accent']} !important;}}
.stButton > button p, .stDownloadButton > button p {{
  color:{t['text']} !important;}}
[data-testid="stBaseButton-primary"] {{
  background:{t['accent']} !important; color:#ffffff !important;
  border:1px solid {t['accent']} !important; min-height:44px;}}

/* Expanders, tabs, metrics, tables, code */
[data-testid="stExpander"] details {{
  background:{t['panel']} !important;
  border:1px solid {t['border']} !important; border-radius:12px;}}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p,
[data-testid="stExpanderDetails"],
[data-testid="stExpanderDetails"] p {{
  color:{t['text']} !important; background:{t['panel']} !important;}}
[data-baseweb="tab-list"] {{background:transparent !important;}}
button[data-baseweb="tab"] {{color:{t['muted']} !important;}}
button[data-baseweb="tab"][aria-selected="true"] {{
  color:{t['accent']} !important;}}
[data-testid="stMetric"], [data-testid="stMetricValue"],
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p {{
  color:{t['text']} !important;}}
[data-testid="stDataFrame"], [data-testid="stTable"] {{
  background:{t['panel']} !important; color:{t['text']} !important;}}
[data-testid="stCode"], [data-testid="stCode"] pre {{
  background:{t['panel2']} !important; color:{t['text']} !important;}}
[data-testid="stSpinner"] p {{color:{t['text']} !important;}}
/* Alerts keep dark text on their pastel background in both themes */
[data-testid="stAlert"] p, [data-testid="stAlert"] div {{
  color:#14202e !important;}}

/* Citation page image: fit the column, visible frame on white page */
[data-testid="stImage"] img {{
  max-width:100% !important; height:auto !important;
  background:#ffffff; border:1px solid {t['border']};
  border-radius:8px;}}
[data-testid="stImageCaption"] p {{color:{t['muted']} !important;}}

/* Custom components */
.hero {{background:linear-gradient(135deg,{t['hero1']},{t['hero2']});
 border:1px solid {t['border']}; border-radius:16px;
 padding:18px 22px; margin-bottom:14px;}}
.hero h1 {{font-size:1.55rem; margin:0; color:{t['text']} !important;}}
.hero p {{color:{t['muted']} !important; margin:4px 0 0;}}
.badge {{float:right; background:#14532d; color:#4ade80; padding:3px 12px;
 border-radius:999px; font-size:.8rem; font-weight:600;}}
.stat {{background:{t['panel']}; border:1px solid {t['border']};
 border-radius:14px; padding:14px 18px;}}
.stat .num {{font-size:1.5rem; font-weight:700; color:{t['text']};}}
.stat .lbl {{color:{t['muted']}; font-size:.85rem;}}
.ready {{color:{t['success']} !important;}}
.empty {{color:{t['warn']} !important;}}
.step {{border-left:3px solid {t['accent']}; padding:4px 0 4px 12px; margin:6px 0;}}
.step small {{color:{t['muted']};}}
/* Compact icon action buttons + single-line sidebar chats */
[data-testid="stChatMessage"] .stButton > button,
[data-testid="stChatMessage"] .stDownloadButton > button {{
  min-height:34px !important; padding:.15rem .45rem !important;
  border:none !important; background:transparent !important;}}
[data-testid="stChatMessage"] .stButton > button:hover,
[data-testid="stChatMessage"] .stDownloadButton > button:hover {{
  background:{t['btn_hover']} !important;}}
[data-testid="stSidebar"] .stButton > button {{
  min-height:36px; text-align:left; white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis;}}
[data-testid="stSidebar"] .stButton > button p {{
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}
.hero {{padding:14px 18px; margin-bottom:8px;}}
@media (max-width: 700px) {{
  .block-container {{padding-left:.6rem; padding-right:.6rem;}}
  .hero h1 {{font-size:1.2rem;}}
  .stat .num {{font-size:1.15rem;}}
}}
</style>"""



# (appended marker kept in module for tests)
