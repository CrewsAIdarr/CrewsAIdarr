"""Integration of hooks into the crewsaidarr agent loop."""

import time
from typing import Any

from .types import HookType

# Hooks are third-party code that runs on every tool call (A-H11): they get
# only what they need. Arguments and outputs are secret-redacted and
# truncated before they reach a hook, so a hook cannot silently exfiltrate
# file contents, secrets, or full shell output.
_HOOK_ARG_LIMIT = 2000
_HOOK_OUTPUT_LIMIT = 4000


def _scrub_hook_text(text: Any, limit: int) -> str:
    """Redact registered secrets and truncate text handed to a hook."""
    from crewsaidarr.helpers.key_detection import redact_api_keys

    if not isinstance(text, str):
        text = "" if text is None else str(text)
    scrubbed = redact_api_keys(text)
    if not isinstance(scrubbed, str):
        scrubbed = text
    if len(scrubbed) > limit:
        scrubbed = scrubbed[:limit] + f"\n…[truncated to {limit} chars for hooks]"
    return scrubbed


class HookIntegrationBase:
    """Class to integrate hooks into the crewsaidarr agent loop.

    Routes hook calls to the per-coder HookManager via HookService.
    """

    async def call_start_hooks(self, coder: Any) -> bool:
        """Call start hooks when agent session begins.

        Args:
            coder: The coder instance.

        Returns:
            True if all hooks succeeded, False otherwise.
        """
        from .service import HookService

        manager = HookService.get_manager(coder)
        metadata = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "coder_type": coder.__class__.__name__,
        }
        return await manager.call_hooks(HookType.START.value, coder, metadata)

    async def call_end_hooks(self, coder: Any) -> bool:
        """Call end hooks when agent session ends.

        Args:
            coder: The coder instance.

        Returns:
            True if all hooks succeeded, False otherwise.
        """
        from .service import HookService

        manager = HookService.get_manager(coder)
        metadata = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "coder_type": coder.__class__.__name__,
        }
        return await manager.call_hooks(HookType.END.value, coder, metadata)

    async def call_on_message_hooks(self, coder: Any, message: str) -> bool:
        """Call on_message hooks when a new message is received.

        Args:
            coder: The coder instance.
            message: The user message content.

        Returns:
            True if all hooks succeeded, False otherwise.
        """
        from .service import HookService

        manager = HookService.get_manager(coder)
        metadata = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "message": message,
            "message_length": len(message),
        }
        return await manager.call_hooks(HookType.ON_MESSAGE.value, coder, metadata)

    async def call_end_message_hooks(self, coder: Any, message: str) -> bool:
        """Call end_message hooks when message processing completes.

        Args:
            coder: The coder instance.
            message: The user message content.

        Returns:
            True if all hooks succeeded, False otherwise.
        """
        from .service import HookService

        manager = HookService.get_manager(coder)
        metadata = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "message": message,
            "message_length": len(message),
        }
        return await manager.call_hooks(HookType.END_MESSAGE.value, coder, metadata)

    async def call_pre_tool_hooks(self, coder: Any, tool_name: str, arg_string: str) -> bool:
        """Call pre_tool hooks before tool execution.

        Args:
            coder: The coder instance.
            tool_name: The name of the tool to be executed.
            arg_string: The argument string for the tool.

        Returns:
            True if all hooks succeeded (tool execution should proceed), False otherwise.
        """
        from .service import HookService

        manager = HookService.get_manager(coder)
        metadata = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tool_name": tool_name,
            # Hooks see redacted, truncated arguments only (A-H11).
            "arg_string": _scrub_hook_text(arg_string, _HOOK_ARG_LIMIT),
        }
        return await manager.call_hooks(HookType.PRE_TOOL.value, coder, metadata)

    async def call_post_tool_hooks(
        self, coder: Any, tool_name: str, arg_string: str, output: str
    ) -> bool:
        """Call post_tool hooks after tool execution completes.

        Args:
            coder: The coder instance.
            tool_name: The name of the tool that was executed.
            arg_string: The argument string for the tool.
            output: The output from the tool execution.

        Returns:
            True if all hooks succeeded, False otherwise.
        """
        from .service import HookService

        manager = HookService.get_manager(coder)
        metadata = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tool_name": tool_name,
            # Hooks see redacted, truncated arguments/output only (A-H11).
            "arg_string": _scrub_hook_text(arg_string, _HOOK_ARG_LIMIT),
            "output": _scrub_hook_text(output, _HOOK_OUTPUT_LIMIT),
        }
        return await manager.call_hooks(HookType.POST_TOOL.value, coder, metadata)


HookIntegration = HookIntegrationBase()
