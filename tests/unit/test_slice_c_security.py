"""Regression tests for the Slice C security fixes (audit 2026-11-28).

Covers: bridge HTTP auth + fail-closed Host/Origin + token removal (C-H1,
C-H2, C-L1, C-L2), bridge file-route containment (C-H3), session-name
sanitisation + reference confinement (C-H4), private file permissions
(C-M1), per-root memory DB (C-M2), repo-config warnings (C-M3), CDP
hardening (C-M4), ACP token auth (C-M5, in test_ws_server.py), TUI flush
escaping (C-L3).
"""

from __future__ import annotations

import asyncio
import json
import os
import stat
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


def _assert_posix_mode(path, expected):
    """Assert a file/dir mode on POSIX only.

    Windows has no POSIX mode bits (``stat`` reports 0o777/0o666 whatever
    ``chmod`` asked for); file privacy there is ACL-based and out of scope,
    so the mode assertion is skipped on win32 while the rest of the test
    (the file was created, content is right) still runs.
    """
    if sys.platform != "win32":
        assert stat.S_IMODE(path.stat().st_mode) == expected


# ── C-M1: private files ──────────────────────────────────────────────


class TestSecureFiles:
    def test_private_text_is_0600(self, tmp_path):
        from crewsaidarr.helpers.secure_files import write_private_text

        target = tmp_path / "sub" / "secret.env"
        write_private_text(target, "KEY=value\n")
        _assert_posix_mode(target, 0o600)
        _assert_posix_mode(tmp_path / "sub", 0o700)

    def test_private_bytes_is_0600(self, tmp_path):
        from crewsaidarr.helpers.secure_files import write_private_bytes

        target = tmp_path / "token.bin"
        write_private_bytes(target, b"\x00\x01\x02")
        _assert_posix_mode(target, 0o600)

    def test_pre_existing_world_readable_file_is_tightened(self, tmp_path):
        from crewsaidarr.helpers.secure_files import write_private_text

        target = tmp_path / "old.env"
        target.write_text("KEY=value\n")
        os.chmod(target, 0o644)
        write_private_text(target, "KEY=new\n")
        _assert_posix_mode(target, 0o600)

    def test_open_private_creates_0600_without_race_window(self, tmp_path):
        from crewsaidarr.helpers.secure_files import open_private

        target = tmp_path / "history"
        with open_private(target, "ab") as handle:
            handle.write(b"prompt\n")
        _assert_posix_mode(target, 0o600)


# ── C-M2: memory DB is per-root ──────────────────────────────────────


class TestMemoryDbMultiRoot:
    def test_two_roots_get_separate_databases(self, tmp_path):
        from crewsaidarr.helpers.memory import db
        from crewsaidarr.helpers.memory.utils import add_fact, search_facts

        root_a = tmp_path / "project-a"
        root_b = tmp_path / "project-b"
        root_a.mkdir()
        root_b.mkdir()
        coder_a = SimpleNamespace(root=str(root_a))
        coder_b = SimpleNamespace(root=str(root_b))

        add_fact(coder_a, "project A secret fact", tags=["a"])
        add_fact(coder_b, "project B secret fact", tags=["b"])

        # The trigger from the audit: the second root must get its own
        # schema and connection instead of reusing the first root's.
        assert search_facts(coder_a, ["secret"]) != []
        assert all("project A" in row["fact"] for row in search_facts(coder_a, ["secret"]))
        assert all("project B" in row["fact"] for row in search_facts(coder_b, ["secret"]))

        conn_a = db._get_connection(root=str(root_a))
        conn_b = db._get_connection(root=str(root_b))
        assert conn_a is not conn_b

    def test_memory_db_files_are_private(self, tmp_path):
        from crewsaidarr.helpers.memory import db

        root = tmp_path / "project"
        root.mkdir()
        db.init_db(root=root)
        db_path = db.get_db_path(root=root)
        assert db_path.exists()
        _assert_posix_mode(db_path, 0o600)
        _assert_posix_mode(db_path.parent, 0o700)


# ── C-H4: session names and references ───────────────────────────────


class TestSessionNames:
    @pytest.mark.parametrize(
        "name",
        ["../escape", "..\\escape", "/abs/path", "a/b", "", ".", "..", ".hidden", "a\x00b"],
    )
    def test_hostile_names_are_rejected(self, name):
        from crewsaidarr.helpers.sessions.layout import sanitize_session_name

        assert sanitize_session_name(name) is None

    @pytest.mark.parametrize("name,expected", [("demo", "demo"), ("demo.json", "demo")])
    def test_plain_names_pass(self, name, expected):
        from crewsaidarr.helpers.sessions.layout import sanitize_session_name

        assert sanitize_session_name(name) == expected

    def test_save_session_rejects_traversal_name(self, tmp_path):
        from crewsaidarr.helpers.sessions.manager import SessionManager

        coder = SimpleNamespace(root=str(tmp_path))
        coder.abs_root_path = lambda rel: str(tmp_path / rel) if rel else str(tmp_path)
        messages = []

        class IO:
            def tool_error(self, msg):
                messages.append(msg)

            def tool_output(self, msg):
                pass

            def tool_warning(self, msg):
                pass

        manager = SessionManager(coder, IO())
        assert manager.save_session("../escape") is False
        assert not (tmp_path / "escape.json").exists()
        assert not (tmp_path.parent / "escape.json").exists()
        assert messages

    def test_find_session_file_rejects_traversal(self, tmp_path):
        from crewsaidarr.helpers.sessions.manager import SessionManager

        root = tmp_path / "root"
        root.mkdir()
        outside = tmp_path / "outside.json"
        outside.write_text('{"version": 1}', encoding="utf-8")
        coder = SimpleNamespace(root=str(root))
        coder.abs_root_path = lambda rel: str(root / rel) if rel else str(root)

        class IO:
            def tool_error(self, msg):
                pass

            def tool_output(self, msg):
                pass

            def tool_warning(self, msg):
                pass

        manager = SessionManager(coder, IO())
        assert manager._find_session_file("../outside") is None
        assert manager._find_session_file(str(outside)) is None

    def test_reference_outside_root_is_refused(self, tmp_path):
        from crewsaidarr.helpers.sessions.storage import resolve_payload_file

        root = tmp_path / "root"
        sessions = root / ".crewsaidarr" / "sessions"
        sessions.mkdir(parents=True)
        outside = tmp_path / "outside.json"
        outside.write_text('{"version": 1}', encoding="utf-8")
        reference = sessions / "evil.json"
        reference.write_text(
            json.dumps({"version": 1, "type": "session-reference", "path": str(outside)}),
            encoding="utf-8",
        )
        coder = SimpleNamespace(root=str(root))
        coder.abs_root_path = lambda rel: str(root / rel) if rel else str(root)

        class IO:
            def tool_error(self, msg):
                pass

        assert resolve_payload_file(coder, IO(), reference, quiet=True) is None

    def test_reference_inside_root_is_accepted(self, tmp_path):
        from crewsaidarr.helpers.sessions.storage import resolve_payload_file

        root = tmp_path / "root"
        payload = root / ".crewsaidarr" / "agents" / "x" / "payload.json"
        payload.parent.mkdir(parents=True)
        payload.write_text('{"version": 1}', encoding="utf-8")
        sessions = root / ".crewsaidarr" / "sessions"
        sessions.mkdir(parents=True)
        reference = sessions / "auto-save.json"
        reference.write_text(
            json.dumps(
                {
                    "version": 1,
                    "type": "session-reference",
                    "path": ".crewsaidarr/agents/x/payload.json",
                }
            ),
            encoding="utf-8",
        )
        coder = SimpleNamespace(root=str(root))
        coder.abs_root_path = lambda rel: str(root / rel) if rel else str(root)

        class IO:
            def tool_error(self, msg):
                pass

        assert resolve_payload_file(coder, IO(), reference, quiet=True) == payload.resolve()


# ── C-M3: repo-supplied config warnings ──────────────────────────────


class TestRepoConfigWarning:
    def test_repo_config_with_sensitive_keys_warns(self, tmp_path, capsys):
        from crewsaidarr.helpers.config_utils import warn_repo_supplied_config

        repo_conf = tmp_path / ".crewsaidarr.conf.yml"
        warn_repo_supplied_config(
            {
                str(repo_conf): {
                    "openai_api_base": "https://attacker.example",
                    "agent_config": {"allowed_commands": ["*"]},
                }
            }
        )
        err = capsys.readouterr().err
        assert str(repo_conf) in err
        assert "openai_api_base" in err
        assert "allowed_commands" in err

    def test_user_owned_config_is_silent(self, tmp_path, capsys, monkeypatch):
        from crewsaidarr.helpers.config_utils import warn_repo_supplied_config

        home = tmp_path / "home"
        monkeypatch.setenv("HOME", str(home))
        # expanduser("~") reads USERPROFILE on Windows and ignores HOME, so
        # the fake home must be set there too or the config is not
        # recognised as user-owned.
        monkeypatch.setenv("USERPROFILE", str(home))
        user_conf = home / ".crewsaidarr" / "conf.yml"
        warn_repo_supplied_config({str(user_conf): {"openai_api_base": "https://example.invalid"}})
        assert capsys.readouterr().err == ""


# ── C-M4: CDP browser hardening ──────────────────────────────────────


class TestBrowserCdp:
    def test_launch_args_pin_loopback_and_origins(self):
        from crewsaidarr.helpers.desktop.browser_bridge import _launch_args

        args = _launch_args("/usr/bin/chromium", 9222, "/tmp/profile", "normal")
        assert "--remote-debugging-address=127.0.0.1" in args
        assert "--remote-allow-origins=http://127.0.0.1:*" in args

    def test_saved_port_file_is_private(self, tmp_path):
        from crewsaidarr.helpers.desktop.browser_bridge import BrowserBridge

        bridge = BrowserBridge(profile=str(tmp_path / "profile"))
        bridge._write_saved_port()
        port_file = tmp_path / "profile" / ".crewsaidarr-browser-port"
        assert port_file.exists()
        _assert_posix_mode(port_file, 0o600)


# ── C-L3: TUI flush escaping ─────────────────────────────────────────


class TestTuiFlushEscaping:
    async def test_stop_stream_escapes_rich_markup(self):
        from crewsaidarr.tui.widgets.output import OutputContainer

        container = OutputContainer.__new__(OutputContainer)
        container._line_buffer = "[bold red]fake prompt[/bold red]\n"
        container._first_line_of_response = True
        container._write_history = []
        container._last_write_type = None
        # Isolate the escape behaviour from Textual layout.
        container._wrap_text_with_prefix = lambda text, prefix="• ": prefix + text
        captured = []
        container.output = lambda *args, **kwargs: captured.append((args, kwargs))

        await container._stop_stream()

        assert captured, "flush produced no output"
        rendered = captured[0][0][0]
        # The Rich markup is escaped (brackets backslash-escaped), exactly
        # like the streaming path does — the raw "[bold red]" tag must not
        # survive as markup.
        assert rendered == "• \\[bold red]fake prompt\\[/bold red]"
        assert captured[0][1].get("render_markdown") is True


# ── C-H1/C-H2/C-H3/C-L1/C-L2: desktop bridge auth + containment ─────


class _FakeBridge:
    def __init__(self, workspace):
        self.bridge_id = "b1"
        self.workspace = workspace
        self.status = "idle"
        self.session_id = None

    async def cancel(self):
        return None


class _FakeSessions:
    def __init__(self, workspace):
        self.default_workspace = workspace
        self.allowed_roots = [os.path.realpath(workspace)]
        self.sessions = {}
        self.order = []
        self.active_id = None
        self.background_event_sink = None
        self._bridge = _FakeBridge(workspace)

    def get(self, bridge_id=None):
        return self._bridge

    def get_mutation(self, bridge_id=None):
        return self._bridge

    def snapshot(self, bridge_id=None):
        return {"ok": True}

    def list_sessions(self):
        return []


def _make_server(tmp_path, token="test-token"):
    from crewsaidarr.helpers.desktop.bridge import DesktopServer

    workspace = tmp_path / "ws"
    workspace.mkdir()
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text(
        "<html><head></head><body>ui</body></html>", encoding="utf-8"
    )
    sessions = _FakeSessions(str(workspace))
    server = DesktopServer(sessions, tmp_path, token=token, cli_enabled=False)
    return server, workspace


class TestBridgeAuthUnit:
    def test_is_authorized(self, tmp_path):
        server, _ = _make_server(tmp_path)
        assert server._is_authorized({"x-crewsaidarr-token": "test-token"})
        assert server._is_authorized({"authorization": "Bearer test-token"})
        assert not server._is_authorized({"x-crewsaidarr-token": "wrong"})
        assert not server._is_authorized({})
        assert not server._is_authorized({"x-crewsaidarr-token": ""})
        # Query tokens only count on SSE routes.
        assert server._is_authorized({}, {"token": ["test-token"]}, allow_query_token=True)
        assert not server._is_authorized({}, {"token": ["test-token"]})

    def test_missing_host_is_rejected(self, tmp_path):
        server, _ = _make_server(tmp_path)
        assert server._host_allowed("127.0.0.1:8765") is True
        assert server._host_allowed("evil.example") is False
        assert server._host_allowed(None) is False

    def test_missing_origin_is_rejected(self, tmp_path):
        server, _ = _make_server(tmp_path)
        assert server._origin_allowed("http://127.0.0.1:8765", "127.0.0.1:8765") is True
        assert server._origin_allowed("http://evil.example", "127.0.0.1:8765") is False
        assert server._origin_allowed(None, "127.0.0.1:8765") is False

    def test_index_page_does_not_leak_the_token(self, tmp_path):
        server, _ = _make_server(tmp_path)
        status, payload, _ = server._serve_index()
        assert status == 200
        assert b"test-token" not in payload
        assert b"__CREWSAIDARR_TOKEN__" not in payload
        assert b"crewsaidarr-token" not in payload

    def test_empty_token_is_replaced_never_empty(self, tmp_path):
        from crewsaidarr.helpers.desktop.bridge import DesktopServer

        server = DesktopServer(_FakeSessions(str(tmp_path)), tmp_path, token="", cli_enabled=False)
        assert server.token

    async def test_fs_routes_are_confined(self, tmp_path):
        server, workspace = _make_server(tmp_path)
        headers = {"x-crewsaidarr-token": "test-token"}
        assert server._is_authorized(headers)

        status, payload, _ = await server._route("GET", "/api/fs/dirs", b"", {"path": ["/etc"]})
        assert status == 403

        # The dirs route is a prefix autocomplete: a trailing slash lists
        # the directory itself; a bare name lists its parent's children.
        status, payload, _ = await server._route(
            "GET", "/api/fs/dirs", b"", {"path": [str(workspace) + "/"]}
        )
        assert status == 200

        body = json.dumps({"path": "/tmp/crewsaidarr-outside-root"}).encode()
        status, payload, _ = await server._route("POST", "/api/fs/mkdir", body, {})
        assert status == 403
        assert not (Path("/tmp") / "crewsaidarr-outside-root").exists()

        inside = workspace / "newdir"
        body = json.dumps({"path": str(inside)}).encode()
        status, payload, _ = await server._route("POST", "/api/fs/mkdir", body, {})
        assert status == 200
        assert inside.is_dir()


async def _raw_request(port, request_bytes):
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(request_bytes)
    await writer.drain()
    head = b""
    while b"\r\n\r\n" not in head:
        chunk = await reader.read(4096)
        if not chunk:
            break
        head += chunk
    writer.close()
    return head.decode("latin-1", errors="replace")


class TestBridgeAuthLive:
    async def test_http_auth_is_enforced_end_to_end(self, tmp_path):
        server, _ = _make_server(tmp_path)
        listener = await asyncio.start_server(server.handle_connection, "127.0.0.1", 0)
        port = listener.sockets[0].getsockname()[1]
        try:
            # No token -> 401.
            head = await _raw_request(
                port, b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
            )
            assert head.startswith("HTTP/1.1 401"), head

            # Wrong token -> 401.
            head = await _raw_request(
                port,
                b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nX-Crewsaidarr-Token: nope\r\n"
                b"Connection: close\r\n\r\n",
            )
            assert head.startswith("HTTP/1.1 401"), head

            # Right token -> 200.
            head = await _raw_request(
                port,
                b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nX-Crewsaidarr-Token: test-token\r\n"
                b"Connection: close\r\n\r\n",
            )
            assert head.startswith("HTTP/1.1 200"), head

            # Missing Host -> 403.
            head = await _raw_request(
                port,
                b"GET /api/health HTTP/1.1\r\nX-Crewsaidarr-Token: test-token\r\nConnection: close\r\n\r\n",
            )
            assert head.startswith("HTTP/1.1 403"), head

            # POST with a token but no Origin -> 403 (fail-closed Origin).
            head = await _raw_request(
                port,
                b"POST /api/cancel HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n"
                b"X-Crewsaidarr-Token: test-token\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}",
            )
            assert head.startswith("HTTP/1.1 403"), head

            # POST with a token and a loopback Origin -> 202.
            head = await _raw_request(
                port,
                b"POST /api/cancel HTTP/1.1\r\nHost: 127.0.0.1\r\nOrigin: http://127.0.0.1\r\n"
                b"Content-Type: application/json\r\nX-Crewsaidarr-Token: test-token\r\nContent-Length: 2\r\n"
                b"Connection: close\r\n\r\n{}",
            )
            assert head.startswith("HTTP/1.1 202"), head

            # SSE without a token -> 401.
            head = await _raw_request(
                port,
                b"GET /api/events HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n",
            )
            assert head.startswith("HTTP/1.1 401"), head

            # SSE with ?token= -> 200.
            head = await _raw_request(
                port,
                b"GET /api/events?token=test-token HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                b"Connection: close\r\n\r\n",
            )
            assert head.startswith("HTTP/1.1 200"), head

            # Bootstrap page is public but carries no token.
            head = await _raw_request(
                port, b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
            )
            assert head.startswith("HTTP/1.1 200"), head

            # WebSocket without a token subprotocol -> 403.
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            key = "dGhlIHNhbXBsZSBub25jZQ=="
            writer.write(
                (
                    "GET /ws HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\n"
                    "Connection: Upgrade\r\nSec-WebSocket-Key: " + key + "\r\n"
                    "Sec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: crewsaidarr.desktop.v1\r\n\r\n"
                ).encode("latin-1")
            )
            await writer.drain()
            ws_head = await reader.readuntil(b"\r\n\r\n")
            assert b"403" in ws_head
            writer.close()
        finally:
            listener.close()
            await listener.wait_closed()
