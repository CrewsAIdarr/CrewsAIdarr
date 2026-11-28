---
parent: Troubleshooting
nav_order: 28
---

# crewsaidarr not found

In some environments the `crewsaidarr` command may not be available on your shell path. This can occur because of permissions/security settings in your OS, and often happens to Windows users.

You may see an error message like this:

> crewsaidarr: The term 'crewsaidarr' is not recognized as a name of a cmdlet, function, script file, or executable program. Check the spelling of the name, or if a path was included, verify that the path is correct and try again.

Below is the most fail safe way to run crewsaidarr in these situations:

```
python -m crewsaidarr
```

You should also consider [installing crewsaidarr using crewsaidarr-install, uv or pipx](../install.html).
