---
title: Connecting to LLMs
nav_order: 55
has_children: true
description: crewsaidarr can connect to most LLMs for AI pair programming.
---

## Recommended models

Crewsaidarr works best with these models, which are skilled at editing code:

- [Gemini 3+](llms/gemini.html)
- [DeepSeek V4+](llms/deepseek.html)
- [Claude 4+](llms/anthropic.html)
- [GPT 5+](llms/openai.html)


## Free models

Crewsaidarr works with a number of **free** API providers:

- [OpenRouter offers free access to many models](https://openrouter.ai/models/?q=free), with limitations on daily usage.

## Local models

Crewsaidarr can also work with local models, for example using [Ollama](llms/ollama.html). It can also access local models that provide an [Open AI compatible API](llms/openai-compat.html).

## Use a capable model

Be aware that crewsaidarr may not work well with less capable models. If you see the model returning code, but crewsaidarr isn't able to edit your files and commit the changes... this is usually because the model isn't capable of properly returning "code edits". Models weaker than GPT 4o may have problems working well with crewsaidarr.
