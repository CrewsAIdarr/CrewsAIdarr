---
parent: Connecting to LLMs
nav_order: 500
---

# DeepSeek

Crewsaidarr can connect to the DeepSeek.com API. To work with DeepSeek's models, you need to set the `DEEPSEEK_API_KEY` environment variable with your [DeepSeek API key](https://platform.deepseek.com/api_keys). The DeepSeek Chat V3 model has a top score on crewsaidarr's code editing benchmark.

First, install crewsaidarr:

```bash
uv tool install crewsaidarr
```

Then configure your API keys:

```
export DEEPSEEK_API_KEY=<key> # Mac/Linux
setx   DEEPSEEK_API_KEY <key> # Windows, restart shell after setx
```

Start working with crewsaidarr and DeepSeek on your codebase:

```bash
# Change directory into your codebase
cd /to/your/project

# Use DeepSeek Chat v3
crewsaidarr --model deepseek/deepseek-chat
```
