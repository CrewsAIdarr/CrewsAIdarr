"""Server sub-module for federating signals between TUI and WebSocket interfaces.

Uses blinker signals as the pub/sub backbone so both the Textual TUI and
WebSocket server can produce and consume the same event streams without
direct coupling.

ACP v2 sub-package provides JSON-RPC 2.0 framing for the Agent Client Protocol.
"""

from crewsaidarr.helpers.server.ws_server import (  # noqa
    WebSocketSignalBridge,
    run_ws_server,
)
