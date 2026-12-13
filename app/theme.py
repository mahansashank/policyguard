"""Plain enterprise look: light workspace, navy header, one accent colour, with a dark mode switch."""
import streamlit as st
CSS = """<style>
header[data-testid="stHeader"] { background: transparent; }
section[data-testid="stSidebar"] { background: #ffffff !important; border-right: 1px solid #d8dee6 !important; }
.pg-hero { background: #14263d !important; border: 0 !important; border-bottom: 3px solid #3b73b9 !important; border-radius: 6px !important; }
.pg-stat, .pg-step { border-radius: 4px !important; }
.pg-step .n { border-radius: 3px !important; }
div[data-testid="stVerticalBlockBorderWrapper"], div[data-testid="stMetric"] { background: #ffffff !important; border-radius: 6px !important; }
div[data-testid="stMetric"] { border: 1px solid #d8dee6 !important; }
[role="tab"] { background: transparent !important; border-radius: 0 !important; padding: .5rem .2rem !important; margin-right: 1.4rem; }
[role="tab"][aria-selected="true"] { border-bottom: 3px solid #1d4e89 !important; }
[role="tab"][aria-selected="true"] p { color: #1d4e89 !important; }
.stButton > button, .stDownloadButton > button { border-radius: 4px !important; }
section[data-testid="stFileUploaderDropzone"] { background: #f8fafc !important; border: 1px dashed #9aa8ba !important; border-radius: 4px !important; }
.pg-title { font-size: 1rem !important; color: #14263d; border-bottom: 1px solid #e3e8ee; padding-bottom: .4rem; margin-bottom: .4rem !important; }
</style>"""

DARK = """<style>
.stApp { background: #0f1622 !important; color: #e5eaf1; }
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp p, .stApp label, .stApp li, .stApp summary,
.stApp [data-testid="stMetricValue"], .stApp [data-testid="stWidgetLabel"] { color: #e5eaf1 !important; }
section[data-testid="stSidebar"], div[data-testid="stVerticalBlockBorderWrapper"], div[data-testid="stMetric"] {
  background: #172131 !important; border-color: #2d3a4f !important; }
.stApp input, .stApp textarea, .stApp [data-baseweb="select"] > div, .stApp [data-baseweb="input"],
.stApp [data-baseweb="base-input"], section[data-testid="stFileUploaderDropzone"], .stApp details, .stApp details summary,
.stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] > button,
div[data-testid="stAudioInput"] > div, [data-baseweb="popover"] ul {
  background: #1e2a3d !important; color: #e5eaf1 !important; border-color: #3a4a63 !important; }
.stButton > button[kind="primary"] { background: #2f6db5 !important; }
.stApp textarea:disabled { -webkit-text-fill-color: #e5eaf1; }
.pg-title { color: #e5eaf1 !important; border-color: #2d3a4f !important; }
[role="tab"][aria-selected="true"] { border-color: #6ea8ef !important; }
[role="tab"][aria-selected="true"] p { color: #6ea8ef !important; }
[data-testid="stAlertContainer"] { background: #1e2a3d !important; border: 1px solid #3a4a63; }
[data-testid="stAlertContainer"] p { color: #e5eaf1 !important; }
[data-testid="stFileUploader"] button { background: #2b3b55 !important; color: #e5eaf1 !important; border-color: #4a5d7c !important; }
[data-testid="stFileUploader"] small, [data-testid="stFileUploader"] span, [data-testid="stFileUploader"] button p,
[data-testid="stCaptionContainer"] p { color: #b8c4d6 !important; }
.stApp input::placeholder, .stApp textarea::placeholder { color: #8a99b0 !important; }
.stApp code { background: #243147 !important; color: #9fd8b8 !important; }
[data-baseweb="select"] * { background-color: #1e2a3d !important; color: #e5eaf1 !important; }
</style>"""


def apply():
    """Draws the switch at the top of the sidebar and loads the matching colours."""
    dark = st.sidebar.toggle("Dark mode", key="dark_mode")
    st.markdown(CSS + (DARK if dark else ""), unsafe_allow_html=True)