"""Paths and global settings. Every directory can be overridden via environment variable."""
import os

ROOT_DIR = os.environ.get("ZAPLINE_ROOT_DIR", "./")
STREAMS_DIR = os.environ.get("ZAPLINE_STREAMS_DIR", "./streams")
PUBLIC_DIR = os.environ.get("ZAPLINE_PUBLIC_DIR", "./dist")
README_DIR = os.environ.get("ZAPLINE_README_DIR", "./.readme")
API_DIR = os.environ.get("ZAPLINE_API_DIR", "./.api")
DATA_DIR = os.environ.get("ZAPLINE_DATA_DIR", "./temp/data")
LOGS_DIR = os.environ.get("ZAPLINE_LOGS_DIR", "./temp/logs")

# Where the channel database lives and where public playlists are hosted.
API_BASE_URL = os.environ.get("ZAPLINE_API_URL", "https://iptv-org.github.io/api")
PUBLIC_BASE_URL = os.environ.get("ZAPLINE_BASE_URL", "https://iptv-org.github.io/iptv")

# GitHub repository used by the issue/discussion automation.
OWNER = os.environ.get("ZAPLINE_OWNER", "iptv-org")
REPO = os.environ.get("ZAPLINE_REPO", "iptv")

EOL = "\r\n"

DATA_FILES = [
    "blocklist", "categories", "channels", "cities", "countries", "feeds",
    "guides", "languages", "logos", "regions", "streams", "subdivisions", "timezones",
]
