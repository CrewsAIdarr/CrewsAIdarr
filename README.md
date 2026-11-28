<p align="center">
  <img src="crewsaidarr/website/assets/crewsaidarr-temp-logo-dark.svg" alt="crewsaidarr logo" width="300" height="96">
</p>


`crewsaidarr` is yet another cli agent crafted for extensibility and customization. For folks who like seeing under the hood, welcome to the fold. Made for nerds, geeks, and the extremely curious.


### Links

[Documentation](https://crewsaidarr.github.io/CrewsAIdarr/docs/)
[Discord Chat](https://discord.gg/AX9ZEA7nJn)
[Issue Queue](https://github.com/CrewsAIdarr/CrewsAIdarr/issues)
[Code Signing Policy](CODE_SIGNING_POLICY.md)


## Installation Instructions
All installation methods export a `crewsaidarr` command that can start the application. This project can be installed using several methods:

#### Verified install (recommended)

Download the installer and its published checksum, verify the checksum, then run it. The checksum file is generated from the exact bytes published on this site when the site is built.

Linux & Mac:

```bash
curl -LsSf -O https://crewsaidarr.github.io/CrewsAIdarr/install.sh -O https://crewsaidarr.github.io/CrewsAIdarr/install.sh.sha256
sha256sum -c install.sh.sha256
sh install.sh
```

Windows (PowerShell):

```powershell
Invoke-WebRequest -Uri https://crewsaidarr.github.io/CrewsAIdarr/install.ps1 -OutFile install.ps1
Invoke-WebRequest -Uri https://crewsaidarr.github.io/CrewsAIdarr/install.ps1.sha256 -OutFile install.ps1.sha256
if ((Get-FileHash install.ps1 -Algorithm SHA256).Hash -ne (Get-Content install.ps1.sha256).Split()[0]) { throw "checksum mismatch" }
powershell -ExecutionPolicy ByPass -File .\install.ps1
```

Note: the checksum file is served from the same origin as the installer, so it proves the download is intact and matches the published release, but it cannot prove anything if crewsaidarr.github.io/CrewsAIdarr itself is compromised. A detached signature is planned as a follow-up; until then, prefer installing a pinned release from PyPI (below) if you need an install you can verify against an independent source.

#### Quick one-liners (unverified)

These download and execute the installer in one step, without checking it first. Prefer the verified install above.

Linux & Mac:

```bash
curl -LsSf https://crewsaidarr.github.io/CrewsAIdarr/install.sh | sh
```

If your system doesn't have curl, you can use wget:

```bash
wget -qO- https://crewsaidarr.github.io/CrewsAIdarr/install.sh | sh
```

Windows:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://crewsaidarr.github.io/CrewsAIdarr/install.ps1 | iex"
```

### Package Installation

```bash
uv pip install --native-tls crewsaidarr
```

or

```bash
pip install crewsaidarr
```

### Tool Installation
```bash
uv tool install --native-tls --python python3.12 crewsaidarr
```

Use the tool installation so crewsaidarr doesn't interfere with your development environment

## Features and Documentation:

* [Agent Mode](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/agent-mode.md)
* [MCP Configuration](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/mcp.md)
* [Skills](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/skills.md)
* [Subagents](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/subagents.md)
* [Creator Mode](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/creator.md)
* [Persistent Memory](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/persistent-memory.md)
* [Session Management](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/sessions.md)
* [Hooks](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/hooks.md)
* [TUI Configuration](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/tui.md)
* [Agent Client Protocol (ACP)](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/api.md)
* [Workspaces](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/workspaces.md)
* [Custom Commands](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/custom-commands.md)
* [Custom System Prompts](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/custom-system-prompts.md)
* [Custom Tools](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/agent-mode.md#creating-custom-tools)
* [Advanced Model Configuration](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/crewsaidarr/website/docs/config/model-aliases.md#advanced-model-settings)

[Additional Documentation](https://crewsaidarr.github.io/CrewsAIdarr/)

## Project Roadmap/Goals

1. **Base Asynchronicity (crewsaidarr coroutine-experiment branch)**
  * [x] Refactor codebase to have the main loop run asynchronously
  * [x] Update test harness to work with new asynchronous methods

2. **Repo Map Accuracy** - [Discussion](https://github.com/CrewsAIdarr/CrewsAIdarr/issues/45)
  * [x] [Bias page ranking toward active/editable files in repo map parsing](https://github.com/Aider-AI/aider/issues/2405)
  * [x] [Include import information in repo map for richer context](https://github.com/Aider-AI/aider/issues/2688)
  * [x] [Handle non-unique symbols that break down in large codebases](https://github.com/Aider-AI/aider/issues/2341)

3. **Context Discovery** - [Discussion - Done with Cymbal Library](https://github.com/CrewsAIdarr/CrewsAIdarr/issues/46)
  * [x] Develop AST-based search capabilities
  * [x] Enhance file search with ripgrep integration
  * [x] Implement RAG (Retrieval-Augmented Generation) for better code retrieval
  * [x] Build an explicit workflow and local tooling for internal discovery mechanisms

4. **Context Delivery** - [Discussion](https://github.com/CrewsAIdarr/CrewsAIdarr/issues/47)
  * [x] Use workflow for internal discovery to better target file snippets needed for specific tasks (ExploreCode and ReadRange)
  * [x] Add support for partial files and code snippets in model completion messages
  * [x] Update message request structure for optimal caching

5. **TUI Experience** - [Discussion](https://github.com/CrewsAIdarr/CrewsAIdarr/issues/48)
  * [x] Add a full TUI (probably using textual) to have a visual interface competitive with the other coding agent terminal programs
  * [x] Re-integrate pretty output formatting
  * [x] Implement a response area, a prompt area with current auto completion capabilities, and a helper area for managing utility commands

6. **Agent Mode** - [Discussion](https://github.com/CrewsAIdarr/CrewsAIdarr/issues/111)
  * [x] Renaming "navigator mode" to "agent mode" for simplicity
  * [x] Add an explicit "finished" internal tool
  * [x] Add a configuration json setting for agent mode to specify allowed local tools to use, tool call limits, etc.
  * [x] Make the system prompts more aggressive about removing unneeded files/content from the context
  * [x] Add a plugin-like system for allowing agent mode to use user-defined tools in simple python files
  * [x] Add a dynamic tool discovery tool to allow the system to have only the tools it needs in context

7. **Sub Agents**
  * [x] Add `/invoke-agent` command to manually branch a sub agent and return a summary to the main context
  * [x] Add an instance-able view of the conversation system so sub agents get their own context and workspaces
  * [x] Modify coder classes to have discrete identifiers for themselves/management utilities for them to have their own slices of the world
  * [x] Refactor global files like todo lists to live inside instance folders to avoid state conflicts
  * [x] Add a `Delegate` tool that launches a sub agent as a background command that the parent model waits for to finish
  * [x] Add visibility into active sub agent calls in TUI

8. **Hooks**
  * [x] Add hooks base class for user defined python hooks with an execute method with type and priority settings
  * [x] Add hook manager that can accept user defined files and command line commands
  * [x] Integrate hook manager with coder classes with hooks for `start`, `end`, `on_message`, `end_message`, `pre_tool`, and `post_tool` 

9. **Efficient File Editing**
  * [x] Explore use of hashline file representation for more targeted file editing
  * [x] Assuming viability, update SEARCH part of SEARCH/REPLACE with hashline identification (Done with new edit format)
  * [x] Update agent mode edit tools to work with hashline identification
  * [x] Update internal file diff representation to support hashline propagation

10. **Dynamic Context Management (Accomplished with subagents, orchestrate, and the facts db)** 
  * [x] Update compaction to use observational memory sub agent calls to generate decision records that are used as the compaction basis
  * [x] Persist decision records to disk for sessions with some settings for managing lifetimes of such persistence
  * [x] Integrate RLM-like facility to extract information from decision records on disk and other definable notes
  * [x] Add a "describe" tool that launches a sub agent workflow that populates an RLM call's context with:
    * Current Conversation History
    * Past Decision Records
    * Repo Map Found Files

11. **Robustness**
  * [ ] Refine Orchestrate tool call for a more intuitive tool calling syntax and system one model integration
  * [x] Unified error message/system state logging inside of `.crewsaidarr` directory

12. **Quality of Life**
  * [ ] Add hot keys support for running repeatable commands like switching between preferred models
  * [x] Creator mode (from `/creator`) that will help users import and create skills and sub agents as needed
  * [x] Scheduled background jobs that can be ran on repeat at an interval while the program is active
  * [ ] Support audio and video inputs across providers

### All Contributors (Both Crewsaidarr and Aider main)

<table>
<tbody>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=dwash96">@dwash96</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=szmania">@szmania</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=johbo">@johbo</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=paul-gauthier">@paul-gauthier</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=tekacs">@tekacs</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ErichBSchulz">@ErichBSchulz</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ei-grad">@ei-grad</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=chrisnestrud">@chrisnestrud</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=joshuavial">@joshuavial</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=chr15m">@chr15m</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=fry69">@fry69</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=gopar">@gopar</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=caseymcc">@caseymcc</a></td>
<td>Quinlan Jager</td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=shladnik">@shladnik</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=tomjuggler">@tomjuggler</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jamwil">@jamwil</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=itlackey">@itlackey</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=JessicaMulein">@JessicaMulein</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=vikash-paf">@vikash-paf</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=titusz">@titusz</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=quinlanjager">@quinlanjager</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=bphd">@bphd</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=synth-mania">@synth-mania</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=daniel-vainsencher">@daniel-vainsencher</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=schpet">@schpet</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=iamFIREcracker">@iamFIREcracker</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jalammar">@jalammar</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=akaihola">@akaihola</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=1broseidon">@1broseidon</a></td>
<td>JV</td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=fahmad91">@fahmad91</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=DinoChiesa">@DinoChiesa</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=itsmeknt">@itsmeknt</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mdeweerd">@mdeweerd</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ivanfioravanti">@ivanfioravanti</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=KennyDizi">@KennyDizi</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=cheahjs">@cheahjs</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=youknow04">@youknow04</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=pjcreath">@pjcreath</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=pcamp">@pcamp</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=miradnanali">@miradnanali</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=o-nix">@o-nix</a></td>
<td>Jonathan Ellis</td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jpshackelford">@jpshackelford</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=BecoKo">@BecoKo</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=codeofdusk">@codeofdusk</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=claui">@claui</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=Taik">@Taik</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=Hambaobao">@Hambaobao</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=therealmarv">@therealmarv</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=muravvv">@muravvv</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=hypn4">@hypn4</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=gmoz22">@gmoz22</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=contributor">@contributor</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=thehunmonkgroup">@thehunmonkgroup</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ctoth">@ctoth</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=gcp">@gcp</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=sentienthouseplant">@sentienthouseplant</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ktakayama">@ktakayama</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=apaz-cli">@apaz-cli</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=tgbender">@tgbender</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=lreeves">@lreeves</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=nims11">@nims11</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=preynal">@preynal</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=zhyu">@zhyu</a></td>
<td>Yutaka Matsubara</td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=burnettk">@burnettk</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=manan-ramnani">@manan-ramnani</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=deansher">@deansher</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=kennyfrc">@kennyfrc</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=lentil32">@lentil32</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=malkoG">@malkoG</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=susliko">@susliko</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mubashir1osmani">@mubashir1osmani</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=TimPut">@TimPut</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=zjy1412">@zjy1412</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=savioursho">@savioursho</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jayeshthk">@jayeshthk</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=brainsparker">@brainsparker</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=FeepingCreature">@FeepingCreature</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=DhirajBhakta">@DhirajBhakta</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=aelaguiz">@aelaguiz</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=misteral">@misteral</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ekrntt">@ekrntt</a></td>
<td>Alexander Kjeldaas</td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=eltociear">@eltociear</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=tao12345666333">@tao12345666333</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jpshack-at-palomar">@jpshack-at-palomar</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mbokinala">@mbokinala</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=yamitzky">@yamitzky</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mobyvb">@mobyvb</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=nicolasperez19">@nicolasperez19</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ozapinq">@ozapinq</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ryanfreckleton">@ryanfreckleton</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=sannysanoff">@sannysanoff</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=smh">@smh</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=nhs000">@nhs000</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=Netzvamp">@Netzvamp</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=rnevius">@rnevius</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=sestrella">@sestrella</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=Skountz">@Skountz</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=StevenTCramer">@StevenTCramer</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=strayer">@strayer</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=taha-yassine">@taha-yassine</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=tamirzb">@tamirzb</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=pcgeek86">@pcgeek86</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=tylersatre">@tylersatre</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=tanavamsikrishna">@tanavamsikrishna</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=varchasgopalaswamy">@varchasgopalaswamy</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=you-n-g">@you-n-g</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=philippeback">@philippeback</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=peterhadlaw">@peterhadlaw</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=pauldw">@pauldw</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=paulmaunders">@paulmaunders</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=omri123">@omri123</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=MatthewZMD">@MatthewZMD</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mbailey">@mbailey</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=golergka">@golergka</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mx3ev">@mx3ev</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mtofano">@mtofano</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=massimo-zaniboni">@massimo-zaniboni</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=maledorak">@maledorak</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mlang">@mlang</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=marcomayer">@marcomayer</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=holoskii">@holoskii</a></td>
<td>wangboxue</td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=rti">@rti</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=prmbiy">@prmbiy</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=omarcinkonis">@omarcinkonis</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=Oct4Pie">@Oct4Pie</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mark-asymbl">@mark-asymbl</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=yazgoo">@yazgoo</a></td>
<td>michal.sliwa</td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mdklab">@mdklab</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=mario7421">@mario7421</a></td>
</tr>
<tr>
<td>liam.liu</td>
<td>kwmiebach</td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=kAIto47802">@kAIto47802</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jvmncs">@jvmncs</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=hydai">@hydai</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=hstoklosa">@hstoklosa</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=gordonlukch">@gordonlukch</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=develmusa">@develmusa</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=coredevorg">@coredevorg</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=cattishly-rgb">@cattishly-rgb</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=cantalupo555">@cantalupo555</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=caetanominuzzo">@caetanominuzzo</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=yzx9">@yzx9</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=zackees">@zackees</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=wietsevenema">@wietsevenema</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=krewenki">@krewenki</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=vinnymac">@vinnymac</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=vlagorsse">@vlagorsse</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=szepeviktor">@szepeviktor</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=elohmeier">@elohmeier</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=emmanuel-ferdman">@emmanuel-ferdman</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=spdustin">@spdustin</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=henderkes">@henderkes</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=daysm">@daysm</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=devriesd">@devriesd</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=daniel-sc">@daniel-sc</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=damms005">@damms005</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=curran">@curran</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=cclauss">@cclauss</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=cjoach">@cjoach</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=csala">@csala</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=bexelbie">@bexelbie</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=branchv">@branchv</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=bkowalik">@bkowalik</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=h0x91b">@h0x91b</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=aroffe99">@aroffe99</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=banjo">@banjo</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=anjor">@anjor</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=andreypopp">@andreypopp</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ivnvxd">@ivnvxd</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=andreakeesys">@andreakeesys</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ameramayreh">@ameramayreh</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=a1ooha">@a1ooha</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=maliayas">@maliayas</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=akirak">@akirak</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=adrianlzt">@adrianlzt</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=codefromthecrypt">@codefromthecrypt</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=aweis89">@aweis89</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=aj47">@aj47</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=ffluk3">@ffluk3</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=lattwood">@lattwood</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=noitcudni">@noitcudni</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=solatis">@solatis</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=webkonstantin">@webkonstantin</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=khulnasoft-bot">@khulnasoft-bot</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=KebobZ">@KebobZ</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=acro5piano">@acro5piano</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=josx">@josx</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=joshvera">@joshvera</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jklina">@jklina</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jkeys089">@jkeys089</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=johanvts">@johanvts</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=joejoinerr">@joejoinerr</a></td>
<td>Jim White</td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=gengjiawen">@gengjiawen</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jevon">@jevon</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jesstelford">@jesstelford</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=JeongJuhyeon">@JeongJuhyeon</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jasonbcox">@jasonbcox</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=jackhallam">@jackhallam</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=Mushoz">@Mushoz</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=zestysoft">@zestysoft</a></td>
</tr>
<tr>
<td>Henry Fraser</td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=gwpl">@gwpl</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=garrett-hopper">@garrett-hopper</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=filiptrplan">@filiptrplan</a></td>
</tr>
<tr>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=FelixLisczyk">@FelixLisczyk</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=evnoj">@evnoj</a></td>
<td><a href="https://github.com/CrewsAIdarr/CrewsAIdarr/commits/main?author=erykwieliczko">@erykwieliczko</a></td>
<td></td>
</tr>
</tbody>
</table>


## License

Apache License 2.0. See [LICENSE.txt](LICENSE.txt).