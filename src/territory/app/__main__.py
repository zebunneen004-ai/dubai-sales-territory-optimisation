"""Open the app in a browser. It runs on this computer only and sends nothing out."""

import sys
from pathlib import Path

from streamlit.web import cli

OPTIONS = {
    "server.address": "localhost",
    "browser.gatherUsageStats": "false",
    "server.maxUploadSize": "50",
    "client.toolbarMode": "minimal",
    "theme.base": "light",
    "theme.primaryColor": "#1f6fcc",
    "server.fileWatcherType": "none",
}

if __name__ == "__main__":
    page = str(Path(__file__).with_name("main.py"))
    settings = [f"--{name}={value}" for name, value in OPTIONS.items()]
    sys.argv = ["streamlit", "run", page, *settings, *sys.argv[1:]]
    cli.main()
