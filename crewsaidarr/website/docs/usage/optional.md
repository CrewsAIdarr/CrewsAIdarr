---
parent: Usage
nav_order: 25
---

# Optional steps

The steps below are completely optional.


## Install git

Crewsaidarr works best if you have git installed. Here are [instructions for installing git in various environments](https://github.com/git-guides/install-git).

## Setup an API key

You need an key from an API provider to work with most models:

- [OpenAI](https://help.openai.com/en/articles/4936850-where-do-i-find-my-secret-api-key) provides o1, o3-mini, gpt-4o and other models. Note that paying for an API key is different than being a "ChatGPT" subscriber.
- [Anthropic](https://docs.anthropic.com/claude/reference/getting-started-with-the-api) provides Claude 3.7 Sonnet and Haiku.
- [DeepSeek](https://platform.deepseek.com/api_keys) provides DeepSeek R1 and DeepSeek Chat V3.
- [OpenRouter](https://openrouter.ai/keys) allows you to access models from many providers using a single key.

You can [store your api keys in configuration or env files](../config/api-keys.html) and they will be loaded automatically whenever you run crewsaidarr.

## Enable Browser automation

Crewsaidarr supports adding web pages to the chat with the `/web <url>` command. When you add a url to the chat, crewsaidarr fetches the page and scrapes its content.

Crewsaidarr uses browser-harness, which ships with crewsaidarr, to render pages that rely on JavaScript. You only need a Chrome or Chromium based browser installed. If no browser can be used, crewsaidarr falls back to plain HTTP requests.


## Enable voice coding 

Crewsaidarr supports [coding with your voice](voice.html) using the in-chat `/voice` command. crewsaidarr uses the [PortAudio](http://www.portaudio.com) library to capture audio. Installing PortAudio is completely optional, but can usually be accomplished like this:

- For Windows, there is no need to install PortAudio.
- For Mac, do `brew install portaudio`
- For Linux, do `sudo apt-get install libportaudio2`
  - Some linux environments may also need `sudo apt install libasound2-plugins`

## Add crewsaidarr to your IDE/editor

You can use [crewsaidarr's `--watch-files` mode](watch.html) to integrate with any IDE or editor.

There are a number of 3rd party crewsaidarr plugins for various IDE/editors. It's not clear how well they are tracking the latest versions of crewsaidarr, so it may be best to just run the latest crewsaidarr in a terminal alongside your editor and use `--watch-files`.

### NeoVim

[joshuavial](https://github.com/joshuavial) provided a NeoVim plugin for crewsaidarr:

[https://github.com/joshuavial/crewsaidarr.nvim](https://github.com/joshuavial/crewsaidarr.nvim)

### VS Code

You can run crewsaidarr inside a VS Code terminal window. There are a number of 3rd party [crewsaidarr plugins for VSCode](https://marketplace.visualstudio.com/search?term=crewsaidarr%20-kodu&target=VSCode&category=All%20categories&sortBy=Relevance).

### Other editors

If you are interested in creating an crewsaidarr plugin for your favorite editor, please let us know by opening a [GitHub issue](https://github.com/CrewsAIdarr/CrewsAIdarr/issues).
