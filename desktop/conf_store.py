"""Compatibility shim: the implementation lives in crewsaidarr.helpers.desktop."""

import sys as _sys

from crewsaidarr.helpers.desktop import conf_store as _impl

_sys.modules[__name__] = _impl
