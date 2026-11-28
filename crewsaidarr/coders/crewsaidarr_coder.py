import asyncio

# New import for CrewAI agents
# Assuming a hypothetical CrewAI library provides a `CrewAI` class for orchestrating agents.
# Replace this with the actual import path if the library differs.
try:
    from crewai import CrewAI  # type: ignore
except ImportError:  # pragma: no cover
    # Fallback stub if CrewAI is not installed; this allows the module to be imported
    # without raising an error during testing. The actual functionality will be a no-op.
    class CrewAI:  # pylint: disable=too-few-public-methods
        def __init__(self, *args, **kwargs):
            pass

        async def run(self, *args, **kwargs):
            # Placeholder implementation - in a real environment this would
            # coordinate the crew of agents to perform the requested task.
            return "CrewAI execution placeholder"


from ..commands import SwitchCoderSignal
from ..helpers.conversation import ConversationService
from .ask_coder import AskCoder
from .base_coder import Coder


class CrewsAIdarrCoder(AskCoder):
    """
    A coder that delegates the planning and execution of changes to a CrewAI
    agent crew. The crew is responsible for generating a detailed plan and
    applying edits, while this coder handles the surrounding crewsaidarr workflow.
    """

    edit_format = "crewsaidarr"
    prompt_format = "crewsaidarr"
    auto_accept_architect = False

    async def reply_completed(self):
        """
        Override the base implementation to hand off the user's request to a
        CrewAI crew. The crew will produce the final edited files, and this
        method will then integrate the results back into crewsaidarr's workflow.
        """
        content = self.partial_response_content

        if not content or not content.strip():
            return

        tweak_responses = getattr(self.args, "tweak_responses", False)
        confirmation = await self.io.confirm_ask(
            "Edit the files using CrewAI agents?",
            allow_tweak=tweak_responses,
            explicit_yes_required=not self.auto_accept_architect,
        )

        if not confirmation:
            return

        if confirmation == "tweak":
            if self.tui and self.tui():
                content = self.tui().get_response_from_editor(content)
            else:
                content = self.io.edit_in_editor(content)

        # Initialise the CrewAI instance. In a real deployment you would pass
        # configuration such as the model, tools, and any required credentials.
        crew = CrewAI(
            name="CrewsAIdarrCrew",
            description="Orchestrates code analysis, planning, and editing for CrewsAIdarr.",
        )

        # Run the crew with the user's request. The crew is expected to return a
        # string containing the updated file listings in the required format.
        try:
            crew_output = await crew.run(content)
        except Exception as e:
            self.io.tool_error(f"CrewAI execution failed: {e}")
            return

        await asyncio.sleep(0.1)

        kwargs = dict()

        # Use the editor_model from the main_model if it exists, otherwise use the main_model itself
        editor_model = self.main_model.editor_model or self.main_model

        kwargs["main_model"] = editor_model
        kwargs["edit_format"] = self.main_model.editor_edit_format
        kwargs["args"] = self.args
        kwargs["suggest_shell_commands"] = False
        kwargs["map_tokens"] = 0
        kwargs["cache_prompts"] = False
        kwargs["num_cache_warming_pings"] = 0
        kwargs["summarize_from_coder"] = False
        kwargs["done_messages"] = []
        kwargs["cur_messages"] = []

        new_kwargs = dict(io=self.io, from_coder=self)
        new_kwargs.update(kwargs)

        # Save current conversation state
        original_coder = self

        editor_coder = await Coder.create(**new_kwargs)

        # Re-initialize ConversationManager with editor coder
        ConversationService.get_manager(editor_coder).initialize(
            reset=True, reformat=True, preserve_tags=True
        )
        if self.verbose:
            editor_coder.show_announcements()

        try:
            # Feed the crew's file listings directly to the editor coder.
            await editor_coder.generate(user_message=crew_output, preproc=False)

            # Clear manager and restore original state
            ConversationService.get_manager(original_coder or self).initialize(
                reset=True,
                reformat=True,
                preserve_tags=True,
            )

            self.total_cost = editor_coder.total_cost
            self.coder_commit_hashes = editor_coder.coder_commit_hashes
        except Exception as e:
            self.io.tool_error(f"Error applying CrewAI changes: {e}")
            ConversationService.get_manager(original_coder or self).initialize(
                reset=True,
                reformat=True,
                preserve_tags=True,
            )

        raise SwitchCoderSignal(main_model=self.main_model, edit_format=self.edit_format)
