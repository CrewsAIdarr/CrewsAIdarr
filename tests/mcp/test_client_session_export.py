"""Regression test: ``crewsaidarr.mcp.server`` must export the SDK names tests patch.

The keepalive, OAuth, and SDK-compat tests patch
``crewsaidarr.mcp.server.ClientSession`` and
``crewsaidarr.mcp.server.streamable_http_client``; ``unittest.mock.patch``
requires the attributes to exist, so importing them only lazily inside
methods broke 30 tests with ``AttributeError`` (CI job 141089157310:
4 failed, 26 errors — the ``streamable_http_client`` patches were masked
behind the ``ClientSession`` fixture failures). The MCP SDK is a hard
dependency (``mcp>=1.24.0``), so the imports live at module level.
"""

from unittest.mock import patch

import crewsaidarr.mcp.server as server_module
from crewsaidarr.mcp.server import ClientSession, streamable_http_client


def test_client_session_exported_at_module_level():
    assert server_module.ClientSession is ClientSession


def test_client_session_is_patchable():
    with patch("crewsaidarr.mcp.server.ClientSession") as mocked:
        assert server_module.ClientSession is mocked


def test_streamable_http_client_exported_at_module_level():
    assert server_module.streamable_http_client is streamable_http_client


def test_streamable_http_client_is_patchable():
    with patch("crewsaidarr.mcp.server.streamable_http_client") as mocked:
        assert server_module.streamable_http_client is mocked
