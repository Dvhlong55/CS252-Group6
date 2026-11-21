"""Streamlit entry point for the same SmartRoute UI used by the presentation server."""

import os
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="SmartRoute · Bình Thạnh", layout="wide",
                   initial_sidebar_state="collapsed")
# A URL is optional. Use the presentation server for a shared, live community
# feed; an unconfigured Streamlit session runs the embedded graph and local feed.
demo_url = os.environ.get("SMARTROUTE_DEMO_URL")
if hasattr(st, "iframe"):
    st.iframe(demo_url or ROOT / "smartroute_demo.html", height=780, alt="SmartRoute Bình Thạnh")
elif demo_url:
    components.iframe(demo_url, height=780, scrolling=True)
else:
    components.html((ROOT / "smartroute_demo.html").read_text(encoding="utf-8"),
                    height=780, scrolling=True)
