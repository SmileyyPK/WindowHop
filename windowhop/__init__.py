"""WindowHop: save window layouts as workspaces and hop between them."""

APP_NAME = "WindowHop"
REPO = "WindowHop"
__version__ = "1.0.0"

try:  # the packaged app gets the version from the release tag
    from ._build_version import VERSION as __version__  # type: ignore  # noqa: F401
except ImportError:
    pass
