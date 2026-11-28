---
parent: Configuration
nav_order: 20
description: Using a .env file to store LLM API keys for crewsaidarr.
---

# Config with .env

You can use a `.env` file to store API keys and other settings for the models you use with crewsaidarr. You can also set many general crewsaidarr options in the `.env` file.

Crewsaidarr will look for a `.env` file in these locations:

- Your home directory.
- The root of your git repo.
- The current directory.
- As specified with the `--env-file <filename>` parameter.

If the files above exist, they will be loaded in that order. Files loaded last will take priority.

> **Tip:**
> See the [API key configuration docs](api-keys.html) for information on how to configure and store your API keys.

## Sample .env file

Below is a sample `.env` file, which you can also [download from GitHub](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/assets/sample.env).

```
##########################################################
# Sample crewsaidarr .env file.
# Place at the root of your git repo.
# Or use `crewsaidarr --env <fname>` to specify.
##########################################################

#################
# LLM parameters:
#
# Include xxx_API_KEY parameters and other params needed for your LLMs.
# See https://crewsaidarr.github.io/CrewsAIdarr/docs/llms.html for details.

## OpenAI
#OPENAI_API_KEY=

## Anthropic
#ANTHROPIC_API_KEY=

##...

#############
# Main model:

## Specify the model to use for the main chat
#CREWSAIDARR_MODEL=

########################
# API Keys and settings:

## Specify the OpenAI API key
#CREWSAIDARR_OPENAI_API_KEY=

## Specify the Anthropic API key
#CREWSAIDARR_ANTHROPIC_API_KEY=

## Specify the api base url
#CREWSAIDARR_OPENAI_API_BASE=

## (deprecated, use --set-env OPENAI_API_TYPE=<value>)
#CREWSAIDARR_OPENAI_API_TYPE=

## (deprecated, use --set-env OPENAI_API_VERSION=<value>)
#CREWSAIDARR_OPENAI_API_VERSION=

## (deprecated, use --set-env OPENAI_API_DEPLOYMENT_ID=<value>)
#CREWSAIDARR_OPENAI_API_DEPLOYMENT_ID=

## (deprecated, use --set-env OPENAI_ORGANIZATION=<value>)
#CREWSAIDARR_OPENAI_ORGANIZATION_ID=

## Set an environment variable (to control API settings, can be used multiple times)
#CREWSAIDARR_SET_ENV=

## Set an API key for a provider (eg: --api-key provider=<key> sets PROVIDER_API_KEY=<key>)
#CREWSAIDARR_API_KEY=

#################
# Model settings:

## List known models which match the (partial) MODEL name
#CREWSAIDARR_LIST_MODELS=

## Specify a file with crewsaidarr model settings for unknown models
#CREWSAIDARR_MODEL_SETTINGS_FILE=.crewsaidarr.model.settings.yml

## Specify a file with context window and costs for unknown models
#CREWSAIDARR_MODEL_METADATA_FILE=.crewsaidarr.model.metadata.json

## Add a model alias (can be used multiple times)
#CREWSAIDARR_ALIAS=

## Set the reasoning_effort API parameter (default: not set)
#CREWSAIDARR_REASONING_EFFORT=

## Set the thinking token budget for models that support it. Use 0 to disable. (default: not set)
#CREWSAIDARR_THINKING_TOKENS=

## Verify the SSL cert when connecting to models (default: True)
#CREWSAIDARR_VERIFY_SSL=true

## Timeout in seconds for API calls (default: None)
#CREWSAIDARR_TIMEOUT=

## Specify what edit format the LLM should use (default: agent)
#CREWSAIDARR_EDIT_FORMAT=

## Use architect edit format for the main chat
#CREWSAIDARR_ARCHITECT=

## Enable/disable automatic acceptance of architect changes (default: True)
#CREWSAIDARR_AUTO_ACCEPT_ARCHITECT=true

## Specify the model to use for commit messages and chat history summarization (default depends on --model)
#CREWSAIDARR_WEAK_MODEL=

## Specify the model to use for editor tasks (default depends on --model)
#CREWSAIDARR_EDITOR_MODEL=

## Specify the edit format for the editor model (default: depends on editor model)
#CREWSAIDARR_EDITOR_EDIT_FORMAT=

## Only work with models that have meta-data available (default: True)
#CREWSAIDARR_SHOW_MODEL_WARNINGS=true

## Check if model accepts settings like reasoning_effort/thinking_tokens (default: True)
#CREWSAIDARR_CHECK_MODEL_ACCEPTS_SETTINGS=true

## Soft limit on tokens for chat history, after which summarization begins. If unspecified, defaults to the model's max_chat_history_tokens.
#CREWSAIDARR_MAX_CHAT_HISTORY_TOKENS=

#################
# Cache settings:

## Enable caching of prompts (default: False)
#CREWSAIDARR_CACHE_PROMPTS=false

## Number of times to ping at 5min intervals to keep prompt cache warm (default: 0)
#CREWSAIDARR_CACHE_KEEPALIVE_PINGS=false

###################
# Repomap settings:

## Suggested number of tokens to use for repo map, use 0 to disable
#CREWSAIDARR_MAP_TOKENS=

## Control how often the repo map is refreshed. Options: auto, always, files, manual (default: auto)
#CREWSAIDARR_MAP_REFRESH=auto

## Multiplier for map tokens when no files are specified (default: 2)
#CREWSAIDARR_MAP_MULTIPLIER_NO_FILES=true

## Maximum line length for the repo map code. Prevents sending crazy long lines of minified JS files etc. (default: 100)
#CREWSAIDARR_MAP_MAX_LINE_LENGTH=100

################
# History Files:

## Specify the chat input history file (default: .crewsaidarr.input.history)
#CREWSAIDARR_INPUT_HISTORY_FILE=.crewsaidarr.input.history

## Specify the chat history file (default: .crewsaidarr.dev.history.md)
#CREWSAIDARR_CHAT_HISTORY_FILE=.crewsaidarr.dev.history.md

## Restore the previous chat history messages (default: False)
#CREWSAIDARR_RESTORE_CHAT_HISTORY=false

## Log the conversation with the LLM to this file (for example, .crewsaidarr.llm.history)
#CREWSAIDARR_LLM_HISTORY_FILE=

##################
# Output settings:

## Use colors suitable for a dark terminal background (default: False)
#CREWSAIDARR_DARK_MODE=false

## Use colors suitable for a light terminal background (default: False)
#CREWSAIDARR_LIGHT_MODE=false

## Enable/disable pretty, colorized output (default: True)
#CREWSAIDARR_PRETTY=true

## Enable/disable streaming responses (default: True)
#CREWSAIDARR_STREAM=true

## Set the color for user input (default: #00cc00)
#CREWSAIDARR_USER_INPUT_COLOR=#00cc00

## Set the color for tool output (default: None)
#CREWSAIDARR_TOOL_OUTPUT_COLOR=

## Set the color for tool error messages (default: #FF2222)
#CREWSAIDARR_TOOL_ERROR_COLOR=#FF2222

## Set the color for tool warning messages (default: #FFA500)
#CREWSAIDARR_TOOL_WARNING_COLOR=#FFA500

## Set the color for assistant output (default: #0088ff)
#CREWSAIDARR_ASSISTANT_OUTPUT_COLOR=#0088ff

## Set the color for the completion menu (default: terminal's default text color)
#CREWSAIDARR_COMPLETION_MENU_COLOR=

## Set the background color for the completion menu (default: terminal's default background color)
#CREWSAIDARR_COMPLETION_MENU_BG_COLOR=

## Set the color for the current item in the completion menu (default: terminal's default background color)
#CREWSAIDARR_COMPLETION_MENU_CURRENT_COLOR=

## Set the background color for the current item in the completion menu (default: terminal's default text color)
#CREWSAIDARR_COMPLETION_MENU_CURRENT_BG_COLOR=

## Set the markdown code theme (default: default, other options include monokai, solarized-dark, solarized-light, or a Pygments builtin style, see https://pygments.org/styles for available themes)
#CREWSAIDARR_CODE_THEME=default

## Show diffs when committing changes (default: False)
#CREWSAIDARR_SHOW_DIFFS=false

###############
# Git settings:

## Enable/disable looking for a git repo (default: True)
#CREWSAIDARR_GIT=true

## Enable/disable adding .crewsaidarr* to .gitignore (default: True)
#CREWSAIDARR_GITIGNORE=true

## Enable/disable the addition of files listed in .gitignore to crewsaidarr's editing scope.
#CREWSAIDARR_ADD_GITIGNORE_FILES=false

## Specify the crewsaidarr ignore file (default: .crewsaidarr.ignore in git root)
#CREWSAIDARR_IGNORE=.crewsaidarr.ignore

## Only consider files in the current subtree of the git repository
#CREWSAIDARR_SUBTREE_ONLY=false

## Enable/disable auto commit of LLM changes (default: True)
#CREWSAIDARR_AUTO_COMMITS=true

## Enable/disable commits when repo is found dirty (default: True)
#CREWSAIDARR_DIRTY_COMMITS=true

## Attribute crewsaidarr code changes in the git author name (default: True). If explicitly set to True, overrides --attribute-co-authored-by precedence.
#CREWSAIDARR_ATTRIBUTE_AUTHOR=

## Attribute crewsaidarr commits in the git committer name (default: True). If explicitly set to True, overrides --attribute-co-authored-by precedence for crewsaidarr edits.
#CREWSAIDARR_ATTRIBUTE_COMMITTER=

## Prefix commit messages with 'crewsaidarr: ' if crewsaidarr authored the changes (default: False)
#CREWSAIDARR_ATTRIBUTE_COMMIT_MESSAGE_AUTHOR=false

## Prefix all commit messages with 'crewsaidarr: ' (default: False)
#CREWSAIDARR_ATTRIBUTE_COMMIT_MESSAGE_COMMITTER=false

## Attribute crewsaidarr edits using the Co-authored-by trailer in the commit message (default: True). If True, this takes precedence over default --attribute-author and --attribute-committer behavior unless they are explicitly set to True.
#CREWSAIDARR_ATTRIBUTE_CO_AUTHORED_BY=true

## Enable/disable git pre-commit hooks with --no-verify (default: False)
#CREWSAIDARR_GIT_COMMIT_VERIFY=false

## Commit all pending changes with a suitable commit message, then exit
#CREWSAIDARR_COMMIT=false

## Specify a custom prompt for generating commit messages
#CREWSAIDARR_COMMIT_PROMPT=

## Perform a dry run without modifying files (default: False)
#CREWSAIDARR_DRY_RUN=false

## Skip the sanity check for the git repository (default: False)
#CREWSAIDARR_SKIP_SANITY_CHECK_REPO=false

## Enable/disable watching files for ai coding comments (default: False)
#CREWSAIDARR_WATCH_FILES=false

########################
# Fixing and committing:

## Lint and fix provided files, or dirty files if none provided
#CREWSAIDARR_LINT=false

## Specify lint commands to run for different languages, eg: "python: flake8 --select=..." (can be used multiple times)
#CREWSAIDARR_LINT_CMD=

## Enable/disable automatic linting after changes (default: True)
#CREWSAIDARR_AUTO_LINT=true

## Specify command to run tests
#CREWSAIDARR_TEST_CMD=

## Enable/disable automatic testing after changes (default: False)
#CREWSAIDARR_AUTO_TEST=false

## Run tests, fix problems found and then exit
#CREWSAIDARR_TEST=false

############
# Analytics:

## Enable/disable analytics for current session (default: random)
#CREWSAIDARR_ANALYTICS=

## Specify a file to log analytics events
#CREWSAIDARR_ANALYTICS_LOG=

## Permanently disable analytics
#CREWSAIDARR_ANALYTICS_DISABLE=false

## Send analytics to custom PostHog instance
#CREWSAIDARR_ANALYTICS_POSTHOG_HOST=

## Send analytics to custom PostHog project
#CREWSAIDARR_ANALYTICS_POSTHOG_PROJECT_API_KEY=

############
# Upgrading:

## Check for updates and return status in the exit code
#CREWSAIDARR_JUST_CHECK_UPDATE=false

## Check for new crewsaidarr versions on launch
#CREWSAIDARR_CHECK_UPDATE=true

## Show release notes on first run of new version (default: None, ask user)
#CREWSAIDARR_SHOW_RELEASE_NOTES=

## Install the latest version from the main branch
#CREWSAIDARR_INSTALL_MAIN_BRANCH=false

## Upgrade crewsaidarr to the latest version from PyPI
#CREWSAIDARR_UPGRADE=false

########
# Modes:

## Specify a single message to send the LLM, process reply then exit (disables chat mode)
#CREWSAIDARR_MESSAGE=

## Specify a file containing the message to send the LLM, process reply, then exit (disables chat mode)
#CREWSAIDARR_MESSAGE_FILE=

## Enable automatic copy/paste of chat between crewsaidarr and web UI (default: False)
#CREWSAIDARR_COPY_PASTE=false

## Apply the changes from the given file instead of running the chat (debug)
#CREWSAIDARR_APPLY=

## Apply clipboard contents as edits using the main model's editor format
#CREWSAIDARR_APPLY_CLIPBOARD_EDITS=false

## Do all startup activities then exit before accepting user input (debug)
#CREWSAIDARR_EXIT=false

## Print the repo map and exit (debug)
#CREWSAIDARR_SHOW_REPO_MAP=false

## Print the system prompts and exit (debug)
#CREWSAIDARR_SHOW_PROMPTS=false

#################
# Voice settings:

## Audio format for voice recording (default: wav). webm and mp3 require ffmpeg
#CREWSAIDARR_VOICE_FORMAT=wav

## Specify the language for voice using ISO 639-1 code (default: auto)
#CREWSAIDARR_VOICE_LANGUAGE=en

## Specify the input device name for voice recording
#CREWSAIDARR_VOICE_INPUT_DEVICE=

#################
# Other settings:

## Specify browser-harness configuration as a JSON/YAML string or file path
#CREWSAIDARR_BROWSER=

## specify a file to edit (can be used multiple times)
#CREWSAIDARR_FILE=

## specify a read-only file (can be used multiple times)
#CREWSAIDARR_READ=

## Use VI editing mode in the terminal (default: False)
#CREWSAIDARR_VIM=false

## Specify the language to use in the chat (default: None, uses system settings)
#CREWSAIDARR_CHAT_LANGUAGE=

## Specify the language to use in the commit message (default: None, user language)
#CREWSAIDARR_COMMIT_LANGUAGE=

## Always say yes to every confirmation
#CREWSAIDARR_YES_ALWAYS=

## Enable verbose output
#CREWSAIDARR_VERBOSE=false

## Load and execute /commands from a file on launch
#CREWSAIDARR_LOAD=

## Specify the encoding for input and output (default: utf-8)
#CREWSAIDARR_ENCODING=utf-8

## Line endings to use when writing files (default: platform)
#CREWSAIDARR_LINE_ENDINGS=platform

## Specify the .env file to load (default: .env in git root)
#CREWSAIDARR_ENV_FILE=.env

## Enable/disable suggesting shell commands (default: True)
#CREWSAIDARR_SUGGEST_SHELL_COMMANDS=true

## Enable/disable fancy input with history and completion (default: True)
#CREWSAIDARR_FANCY_INPUT=true

## Enable/disable multi-line input mode with Meta-Enter to submit (default: False)
#CREWSAIDARR_MULTILINE=false

## Enable/disable terminal bell notifications when LLM responses are ready (default: False)
#CREWSAIDARR_NOTIFICATIONS=false

## Specify a command to run for notifications instead of the terminal bell. If not specified, a default command for your OS may be used.
#CREWSAIDARR_NOTIFICATIONS_COMMAND=

## Enable/disable detection and offering to add URLs to chat (default: True)
#CREWSAIDARR_DETECT_URLS=true

## Specify which editor to use for the /editor command
#CREWSAIDARR_EDITOR=

## Print shell completion script for the specified SHELL and exit. Supported shells: bash, tcsh, zsh. Example: crewsaidarr --shell-completions bash
#CREWSAIDARR_SHELL_COMPLETIONS=

############################
# Deprecated model settings:

## Use claude-3-opus-20240229 model for the main chat (deprecated, use --model)
#CREWSAIDARR_OPUS=false

## Use anthropic/claude-3-7-sonnet-20250219 model for the main chat (deprecated, use --model)
#CREWSAIDARR_SONNET=false

## Use claude-3-5-haiku-20241022 model for the main chat (deprecated, use --model)
#CREWSAIDARR_HAIKU=false

## Use gpt-4-0613 model for the main chat (deprecated, use --model)
#CREWSAIDARR_4=false

## Use gpt-4o model for the main chat (deprecated, use --model)
#CREWSAIDARR_4O=false

## Use gpt-4o-mini model for the main chat (deprecated, use --model)
#CREWSAIDARR_MINI=false

## Use gpt-4-1106-preview model for the main chat (deprecated, use --model)
#CREWSAIDARR_4_TURBO=false

## Use gpt-3.5-turbo model for the main chat (deprecated, use --model)
#CREWSAIDARR_35TURBO=false

## Use deepseek/deepseek-chat model for the main chat (deprecated, use --model)
#CREWSAIDARR_DEEPSEEK=false

## Use o1-mini model for the main chat (deprecated, use --model)
#CREWSAIDARR_O1_MINI=false

## Use o1-preview model for the main chat (deprecated, use --model)
#CREWSAIDARR_O1_PREVIEW=false
```
