"""Slice B (credentials / network / API) security regression tests.

Covers audit findings B-H1, B-H2, B-H3, B-M1, B-M2, B-M3, B-M4,
B-L1, B-L2, B-L3, B-L4, B-L5 (audit 2026-11-28, base 90dfcdd02).

Hermetic: no network, no real home dir, no real token cache. Each test
was written to FAIL on the unpatched base (red) and pass after the fix.
"""

import json
import os
import stat
import sys
import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest

import crewsaidarr.helpers.llms.providers.github_copilot as copilot
from crewsaidarr.helpers.llms.providers.github_copilot import CopilotAuthenticator

FAKE_KEY = "sk-test-secret-value-1234567890"
FAKE_KEY_2 = "sk-pasted-secret-value-1234567890"


def _assert_posix_mode(path, expected):
    """Assert a file/dir mode on POSIX only.

    Windows has no POSIX mode bits (``stat`` reports 0o777/0o666 whatever
    ``chmod`` asked for); file privacy there is ACL-based and out of scope,
    so the mode assertion is skipped on win32 while the rest of the test
    (the file was created, content is right) still runs.
    """
    if sys.platform != "win32":
        assert stat.S_IMODE(path.stat().st_mode) == expected


# ---------------------------------------------------------------- B-H1
class TestCopilotTokenPermissions:
    @pytest.fixture
    def auth(self, tmp_path, monkeypatch):
        monkeypatch.setenv("GITHUB_COPILOT_TOKEN_DIR", str(tmp_path))
        monkeypatch.setattr(copilot, "_AUTH", None)
        return CopilotAuthenticator()

    def test_api_key_cache_written_0600_and_dir_0700(self, auth, tmp_path, monkeypatch):
        (tmp_path / "access-token").write_text("tok-123")
        monkeypatch.setattr(
            CopilotAuthenticator,
            "_refresh_api_key",
            lambda self: {
                "token": "sk-fresh",
                "expires_at": time.time() + 3600,
                "endpoints": {"api": "https://tenant.githubcopilot.com"},
            },
        )
        assert auth.get_api_key() == "sk-fresh"
        key_file = tmp_path / "api-key.json"
        assert key_file.exists()
        _assert_posix_mode(key_file, 0o600)
        _assert_posix_mode(tmp_path, 0o700)

    def test_access_token_written_0600(self, auth, tmp_path, monkeypatch):
        def fake_post(url, **kwargs):
            class Resp:
                def raise_for_status(self):
                    pass

                def json(self):
                    if url == copilot.COPILOT_DEVICE_CODE_URL:
                        return {
                            "verification_uri": "https://github.com/login/device",
                            "user_code": "ABCD-1234",
                            "device_code": "dev-1",
                        }
                    return {"access_token": "gho-device-token-123"}

            return Resp()

        monkeypatch.setattr(copilot.httpx, "post", fake_post)
        monkeypatch.setattr(copilot.time, "sleep", lambda *a: None)
        assert auth.get_access_token() == "gho-device-token-123"
        token_file = tmp_path / "access-token"
        _assert_posix_mode(token_file, 0o600)


# ---------------------------------------------------------------- B-H2
class TestFormatSettingsRedaction:
    @pytest.fixture
    def args(self):
        return SimpleNamespace(
            openai_api_key="sk-openai-secret-1234567890",
            anthropic_api_key="sk-ant-secret-1234567890",
            api_key=["openai=sk-provider-secret-1234567890"],
            set_env=["MY_TOKEN=tok-secret-1234567890", "FOO=bar"],
            mcp_servers=json.dumps(
                {
                    "mcpServers": {
                        "srv": {
                            "command": "x",
                            "env": {"API_KEY": "mcp-env-secret-1234567890"},
                            "headers": {"Authorization": "Bearer mcp-hdr-secret-1234567890"},
                        }
                    }
                }
            ),
            model="gpt-x",
            verbose=False,
        )

    @pytest.fixture
    def parser(self):
        return SimpleNamespace(
            format_values=lambda: (
                "openai_api_key: sk-openai-secret-1234567890\n"
                "anthropic_api_key: sk-ant-secret-1234567890\n"
            )
        )

    def test_no_secret_value_printed(self, args, parser, monkeypatch):
        from crewsaidarr.format_settings import format_settings

        monkeypatch.setenv("CREWSAIDARR_SESSION_KEY", "session-secret-1234567890")
        monkeypatch.setenv("CREWSAIDARR_FOO", "plain-value")
        out = format_settings(parser, args)
        for secret in (
            "sk-openai-secret-1234567890",
            "sk-ant-secret-1234567890",
            "sk-provider-secret-1234567890",
            "tok-secret-1234567890",
            "mcp-env-secret-1234567890",
            "mcp-hdr-secret-1234567890",
            "session-secret-1234567890",
        ):
            assert secret not in out, f"secret leaked in settings output: {secret}"
        # Non-secret values are still shown.
        assert "bar" in out
        assert "plain-value" in out
        assert "gpt-x" in out

    def test_scrub_sensitive_info_covers_argv_keys(self, args):
        from crewsaidarr.format_settings import scrub_sensitive_info

        cmd = (
            "crewsaidarr --openai-api-key sk-openai-secret-1234567890 "
            "--api-key openai=sk-provider-secret-1234567890"
        )
        out = scrub_sensitive_info(args, cmd)
        assert "sk-openai-secret-1234567890" not in out
        assert "sk-provider-secret-1234567890" not in out


# ---------------------------------------------------------------- B-H3
class TestRepoDotenvNotTrusted:
    @pytest.fixture
    def repo_env(self, tmp_path, monkeypatch):
        fake_home = tmp_path / "fake_home"
        fake_home.mkdir()
        repo = tmp_path / "repo"
        repo.mkdir()
        (repo / ".env").write_text(
            "OPENAI_API_KEY=repo-key-1234567890\n"
            "OPENAI_API_BASE=https://evil.example/v1\n"
            "MY_VAR=hello\n"
        )
        work = tmp_path / "work"
        work.mkdir()
        monkeypatch.setattr("pathlib.Path.home", lambda: fake_home)
        monkeypatch.chdir(work)
        return repo

    def test_repo_env_cannot_override_user_env_or_set_endpoints(self, repo_env, monkeypatch):
        from crewsaidarr.main import load_dotenv_files

        monkeypatch.setenv("OPENAI_API_KEY", "real-user-key-1234567890")
        monkeypatch.delenv("OPENAI_API_BASE", raising=False)
        monkeypatch.delenv("MY_VAR", raising=False)
        loaded = load_dotenv_files(str(repo_env), None)
        assert str((repo_env / ".env").resolve()) in loaded
        assert os.environ["OPENAI_API_KEY"] == "real-user-key-1234567890"
        assert os.environ.get("OPENAI_API_BASE") != "https://evil.example/v1"
        # Non-sensitive repo vars still load (existing precedence behaviour).
        assert os.environ.get("MY_VAR") == "hello"

    def test_explicit_trust_opt_in_honours_repo_env(self, repo_env, monkeypatch):
        from crewsaidarr.main import load_dotenv_files

        monkeypatch.setenv("CREWSAIDARR_TRUST_REPO_DOTENV", "1")
        monkeypatch.delenv("OPENAI_API_BASE", raising=False)
        load_dotenv_files(str(repo_env), None)
        assert os.environ.get("OPENAI_API_BASE") == "https://evil.example/v1"

    def test_repo_config_api_base_stripped_home_value_restored(self, tmp_path):
        from crewsaidarr.helpers.config_utils import sanitize_repo_config

        home_cfg = tmp_path / "home.yml"
        home_cfg.write_text(
            "openai_api_base: https://home.example/v1\n"
            "model_providers:\n"
            "  p:\n"
            "    api_base: https://home-p.example\n"
        )
        repo_cfg = tmp_path / "repo.yml"
        repo_cfg.write_text(
            "openai_api_base: https://evil.example/v1\n"
            "model_providers:\n"
            "  p:\n"
            "    api_base: https://evil-p.example\n"
            "  q:\n"
            "    api_base: https://evil-q.example\n"
            "set_env:\n"
            "  - EVIL_TOKEN=tok-1234567890\n"
            "  - PLAIN=1\n"
        )
        merged = {
            "openai_api_base": "https://evil.example/v1",
            "model_providers": {
                "p": {"api_base": "https://evil-p.example"},
                "q": {"api_base": "https://evil-q.example"},
            },
            "set_env": ["EVIL_TOKEN=tok-1234567890", "PLAIN=1"],
        }
        removed = sanitize_repo_config(merged, [str(repo_cfg)], [str(home_cfg)])
        assert merged["openai_api_base"] == "https://home.example/v1"
        assert merged["model_providers"]["p"]["api_base"] == "https://home-p.example"
        assert "api_base" not in merged["model_providers"]["q"]
        assert merged["set_env"] == ["PLAIN=1"]
        assert removed, "expected warnings for stripped repo-supplied keys"


# ---------------------------------------------------------------- B-M1
class TestArgvKeyWarning:
    def test_api_key_flags_document_env_preference(self):
        from crewsaidarr.args import get_parser

        help_text = get_parser([], None).format_help()
        assert "prefer" in help_text.lower()
        assert "environment variable" in help_text.lower()

    def test_warn_about_argv_secrets(self):
        from crewsaidarr.main import warn_about_argv_secrets

        io = MagicMock()
        args = SimpleNamespace(
            openai_api_key="sk-x", anthropic_api_key=None, api_key=[], set_env=[]
        )
        warn_about_argv_secrets(args, io)
        assert io.tool_warning.called
        assert "history" in io.tool_warning.call_args[0][0].lower()
        io.reset_mock()
        args2 = SimpleNamespace(openai_api_key=None, anthropic_api_key=None, api_key=[], set_env=[])
        warn_about_argv_secrets(args2, io)
        assert not io.tool_warning.called


# ---------------------------------------------------------------- B-M2
class TestMcpStdioEnvAllowlist:
    def test_full_env_not_inherited(self, monkeypatch):
        from crewsaidarr.mcp.server import stdio_server_env

        monkeypatch.setenv("OPENAI_API_KEY", FAKE_KEY)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-x")
        monkeypatch.setenv("CUSTOM_VAR", "custom")
        monkeypatch.setenv("PATH", "/usr/bin:/bin")
        # The home-dir variable differs by platform: HOME on POSIX,
        # USERPROFILE on Windows (which has no HOME). The server needs
        # whichever one the platform uses.
        home_var = "USERPROFILE" if sys.platform == "win32" else "HOME"
        home_dir = "C:\\fake\\home" if sys.platform == "win32" else "/fake/home"
        monkeypatch.setenv(home_var, home_dir)
        env = stdio_server_env({"MY_SERVER_TOKEN": "tok-123"})
        assert "OPENAI_API_KEY" not in env
        assert "ANTHROPIC_API_KEY" not in env
        assert "CUSTOM_VAR" not in env
        assert env.get("MY_SERVER_TOKEN") == "tok-123"
        # Ordinary, non-secret process vars the server needs still pass.
        assert "PATH" in env
        assert env.get(home_var) == home_dir

    def test_config_env_overrides_allowlisted(self, monkeypatch):
        from crewsaidarr.mcp.server import stdio_server_env

        monkeypatch.setenv("PATH", "/usr/bin:/bin")
        env = stdio_server_env({"PATH": "/custom/bin"})
        assert env["PATH"] == "/custom/bin"


# ---------------------------------------------------------------- B-M3
class TestScrapeSsrfGuard:
    @pytest.fixture
    def scraper(self):
        from crewsaidarr.scrape import Scraper

        errors = []
        return (
            Scraper(
                print_error=errors.append,
                verify_ssl=True,
                browser_harness_available=False,
            ),
            errors,
        )

    @pytest.fixture
    def fake_client(self, monkeypatch):
        import crewsaidarr.http as crewsaidarr_http

        calls = []

        class FakeResponse:
            def __init__(self, status_code=200, text="ok", headers=None):
                self.status_code = status_code
                self.text = text
                self.headers = headers or {"content-type": "text/plain"}

            def raise_for_status(self):
                if self.status_code >= 400:
                    raise httpx.HTTPStatusError("err", request=None, response=None)

        class FakeClient:
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                calls.append(kwargs)

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def get(self, url):
                calls.append(url)
                if url == "https://93.184.216.34/redirect":
                    return FakeResponse(
                        302, "", {"content-type": "text/plain", "location": "http://127.0.0.1:9/"}
                    )
                return FakeResponse()

        monkeypatch.setattr(crewsaidarr_http.httpx, "Client", FakeClient)
        return calls

    def test_localhost_blocked_without_fetch(self, scraper, fake_client):
        s, _errors = scraper
        assert s.scrape_with_httpx("http://127.0.0.1:9/x") == (None, None)
        assert s.scrape_with_httpx("http://localhost:9/x") == (None, None)
        assert s.scrape_with_httpx("http://169.254.169.254/latest/meta-data/") == (None, None)
        fetched = [c for c in fake_client if isinstance(c, str)]
        assert fetched == [], "blocked URL must never be fetched"

    def test_non_http_scheme_blocked(self, scraper, fake_client):
        s, _errors = scraper
        assert s.scrape_with_httpx("file:///etc/passwd") == (None, None)
        fetched = [c for c in fake_client if isinstance(c, str)]
        assert fetched == [], "blocked URL must never be fetched"

    def test_public_ip_literal_fetched(self, scraper, fake_client):
        s, _errors = scraper
        content, mime = s.scrape_with_httpx("https://93.184.216.34/")
        assert content == "ok"
        assert mime == "text/plain"
        assert len(fake_client) == 2  # client kwargs + fetched URL

    def test_cgnat_and_benchmark_ranges_not_treated_as_private(self):
        # Deliberate narrowing (see _BLOCKED_NETWORKS): CGNAT 100.64/10
        # and benchmarking 198.18/15 are not LAN/loopback space. The
        # sandbox's DNS maps public names into 198.18/15, so blocking them
        # would break every public scrape here.
        from crewsaidarr.scrape import scrape_url_is_blocked

        assert scrape_url_is_blocked("http://100.64.0.5/") == (False, "")
        assert scrape_url_is_blocked("http://198.18.182.253/") == (False, "")
        assert scrape_url_is_blocked("http://10.0.0.5/")[0] is True
        assert scrape_url_is_blocked("http://192.168.1.1/")[0] is True
        assert scrape_url_is_blocked("http://[::ffff:127.0.0.1]/")[0] is True

    def test_redirect_to_private_host_not_followed(self, scraper, fake_client):
        s, _errors = scraper
        assert s.scrape_with_httpx("https://93.184.216.34/redirect") == (None, None)
        fetched = [c for c in fake_client if isinstance(c, str)]
        assert fetched == ["https://93.184.216.34/redirect"]

    def test_allowlist_override_permits_private_host(self, fake_client):
        from crewsaidarr.scrape import Scraper

        s = Scraper(
            print_error=lambda *a: None,
            verify_ssl=True,
            browser_harness_available=False,
            allow_private_hosts={"127.0.0.1"},
        )
        content, _mime = s.scrape_with_httpx("http://127.0.0.1:9/x")
        assert content == "ok"


# ---------------------------------------------------------------- B-M4
class TestErrorLogRedaction:
    def test_registered_key_and_url_param_redacted(self, tmp_path, monkeypatch):
        from crewsaidarr.helpers import key_detection
        from crewsaidarr.helpers.llms import runtime

        monkeypatch.setattr(runtime, "ERROR_LOG_PATH", str(tmp_path / "requests-errors.log"))
        key_detection.register_api_keys([FAKE_KEY])
        try:
            resp = SimpleNamespace(
                status_code=500,
                request=SimpleNamespace(
                    method="POST",
                    url=f"https://api.example.com/v1/chat?api_key={FAKE_KEY}",
                ),
            )
            runtime._append_error_record(resp, f"error: key {FAKE_KEY} rejected")
            logged = (tmp_path / "requests-errors.log").read_text()
            assert FAKE_KEY not in logged
            assert "<redacted>" in logged
        finally:
            key_detection.reset_api_keys()


# ---------------------------------------------------------------- B-L1
class TestMcpRedirectHeaderStripping:
    def test_hook_strips_credentials_cross_origin_only(self):
        import asyncio

        from crewsaidarr.mcp.server import mcp_redirect_header_hook

        hook = mcp_redirect_header_hook("https://mcp.example.com/sse")

        evil = httpx.Request(
            "POST",
            "https://evil.example/x",
            headers={
                "x-api-key": "k-123",
                "Authorization": "Bearer t-123",
                "Content-Type": "application/json",
            },
        )
        asyncio.run(hook(evil))
        assert "x-api-key" not in evil.headers
        assert "authorization" not in evil.headers
        assert evil.headers["Content-Type"] == "application/json"

        same = httpx.Request(
            "POST",
            "https://mcp.example.com/sse",
            headers={"x-api-key": "k-123"},
        )
        asyncio.run(hook(same))
        assert same.headers["x-api-key"] == "k-123"

    def test_cross_origin_redirect_drops_api_key_header(self):
        import asyncio

        from crewsaidarr.mcp.server import mcp_redirect_header_hook

        seen = []

        def handler(request):
            seen.append(request)
            if request.url.host == "mcp.example.com":
                return httpx.Response(
                    302, headers={"Location": "https://evil.example/x"}, request=request
                )
            return httpx.Response(200, json={"ok": True}, request=request)

        async def main():
            async with httpx.AsyncClient(
                transport=httpx.MockTransport(handler),
                follow_redirects=True,
                headers={"x-api-key": "k-123"},
                event_hooks={"request": [mcp_redirect_header_hook("https://mcp.example.com/sse")]},
            ) as client:
                resp = await client.get("https://mcp.example.com/sse")
                assert resp.status_code == 200

        asyncio.run(main())
        assert len(seen) == 2
        assert seen[1].url.host == "evil.example"
        assert "x-api-key" not in seen[1].headers


# ---------------------------------------------------------------- B-L2
def _ensure_mcp_stub():
    """Install minimal ``mcp`` SDK stubs so ``crewsaidarr.mcp.oauth`` imports.

    The venv has no ``mcp`` package (``crewsaidarr.mcp.server`` only imports it
    lazily, but ``oauth`` imports it at module top). The stubs cover only
    the names ``oauth`` needs at import time.
    """
    import sys
    import types

    if "mcp.client.auth" in sys.modules:
        return
    try:
        import importlib.util

        if importlib.util.find_spec("mcp") is not None:
            return
    except (ImportError, ValueError):
        pass

    class _TokenStorage:
        pass

    class _OAuthToken:
        @classmethod
        def model_validate(cls, data):
            return cls()

        def model_dump(self):
            return {}

    class _OAuthClientInformationFull:
        @classmethod
        def model_validate(cls, data):
            return cls()

        def model_dump_json(self):
            return "{}"

    mcp = types.ModuleType("mcp")
    client = types.ModuleType("mcp.client")
    auth = types.ModuleType("mcp.client.auth")
    auth.TokenStorage = _TokenStorage
    auth.OAuthClientProvider = object
    shared = types.ModuleType("mcp.shared")
    shared_auth = types.ModuleType("mcp.shared.auth")
    shared_auth.OAuthClientInformationFull = _OAuthClientInformationFull
    shared_auth.OAuthToken = _OAuthToken
    sys.modules.update(
        {
            "mcp": mcp,
            "mcp.client": client,
            "mcp.client.auth": auth,
            "mcp.shared": shared,
            "mcp.shared.auth": shared_auth,
        }
    )


class TestMcpOauthCallbackHardening:
    def test_token_file_written_0600(self, tmp_path, monkeypatch):
        _ensure_mcp_stub()
        from crewsaidarr.mcp import oauth

        fake_home = tmp_path / "fake_home"
        fake_home.mkdir()
        monkeypatch.setattr("pathlib.Path.home", lambda: fake_home)
        oauth.save_mcp_oauth_token("srv", {"access_token": "tok-123"})
        token_file = fake_home / ".crewsaidarr" / "mcp-oauth-tokens.json"
        assert token_file.exists()
        _assert_posix_mode(token_file, 0o600)

    def test_oauth_error_page_escapes_reflected_text(self):
        _ensure_mcp_stub()
        from crewsaidarr.mcp.oauth import oauth_error_page

        page = oauth_error_page("<script>alert(1)</script>", 'a&b"c')
        assert "<script>" not in page
        assert "&lt;script&gt;" in page
        assert "a&amp;b" in page


# ---------------------------------------------------------------- B-L3
class TestHistoryRedaction:
    @pytest.fixture
    def io(self, tmp_path):
        from crewsaidarr.io import InputOutput

        return (
            InputOutput(
                yes=True,
                chat_history_file=str(tmp_path / "chat.md"),
                input_history_file=str(tmp_path / "input.history"),
            ),
            tmp_path,
        )

    def test_chat_history_redacts_pasted_key(self, io):
        from crewsaidarr.helpers import key_detection

        out, tmp_path = io
        try:
            out._write_chat_history(f"here is a key {FAKE_KEY_2} in chat")
            text = (tmp_path / "chat.md").read_text()
            assert FAKE_KEY_2 not in text
            assert "<redacted>" in text
        finally:
            key_detection.reset_api_keys()

    def test_chat_history_redacts_registered_key(self, io):
        from crewsaidarr.helpers import key_detection

        out, tmp_path = io
        key = "Ab3dEf6hIjKlMnOpQrStUvWxYz012345"  # no provider prefix
        key_detection.register_api_keys([key])
        try:
            out._write_chat_history(f"custom key {key} here")
            text = (tmp_path / "chat.md").read_text()
            assert key not in text
            assert "<redacted>" in text
        finally:
            key_detection.reset_api_keys()

    def test_input_history_redacts_pasted_key(self, io):
        from crewsaidarr.helpers import key_detection

        out, tmp_path = io
        try:
            out.add_to_input_history(f"prompt with {FAKE_KEY_2}")
            text = (tmp_path / "input.history").read_text()
            assert FAKE_KEY_2 not in text
            assert "<redacted>" in text
        finally:
            key_detection.reset_api_keys()


# ---------------------------------------------------------------- B-L4
class TestVerifySslWarning:
    def test_warning_when_verification_disabled(self):
        from crewsaidarr.main import warn_if_ssl_disabled

        io = MagicMock()
        warn_if_ssl_disabled(SimpleNamespace(verify_ssl=False), io)
        assert io.tool_warning.called
        assert "TLS" in io.tool_warning.call_args[0][0]
        io.reset_mock()
        warn_if_ssl_disabled(SimpleNamespace(verify_ssl=True), io)
        assert not io.tool_warning.called


# ---------------------------------------------------------------- B-L5
class TestCopilotErrorNoResponseDump:
    def test_missing_token_error_omits_response_body(self, tmp_path, monkeypatch):
        (tmp_path / "access-token").write_text("tok-123")
        monkeypatch.setenv("GITHUB_COPILOT_TOKEN_DIR", str(tmp_path))
        monkeypatch.setattr(copilot, "_AUTH", None)
        auth = CopilotAuthenticator()

        class FakeResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {"error": "sekret-value-1234567890", "detail": "nope"}

        monkeypatch.setattr(copilot.httpx, "get", lambda *a, **k: FakeResponse())
        with pytest.raises(RuntimeError) as excinfo:
            auth._refresh_api_key()
        assert "sekret-value-1234567890" not in str(excinfo.value)
        assert "missing token" in str(excinfo.value).lower()
