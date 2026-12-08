"""GKE Standard CIS audit tool."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("cis-gke-audit")
except PackageNotFoundError:
    __version__ = "0.1.0"
