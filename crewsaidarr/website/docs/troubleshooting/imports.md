---
parent: Troubleshooting
nav_order: 28
---

# Dependency versions

Crewsaidarr expects to be installed with the correct versions of all of its required dependencies.

If you've been linked to this doc from a GitHub issue, or if crewsaidarr is reporting `ImportErrors` it is likely that your crewsaidarr install is using incorrect dependencies.


## Avoid package conflicts

If you are using crewsaidarr to work on a python project, sometimes your project will require specific versions of python packages which conflict with the versions that crewsaidarr requires. If this happens, you may see errors like these when running pip installs:

```
crewsaidarr 0.97.3 requires somepackage==X.Y.Z, but you have somepackage U.W.V which is incompatible. 
```

## Install with crewsaidarr-install, uv or pipx

If you are having dependency problems you should consider [installing crewsaidarr using crewsaidarr-install, uv or pipx](../install.html). This will ensure that crewsaidarr is installed in its own python environment, with the correct set of dependencies.

## Package managers like Homebrew, AUR, ports

Package managers often install crewsaidarr with the wrong dependencies, leading to import errors and other problems.

It is recommended to [install crewsaidarr using crewsaidarr-install, uv or pipx](../install.html).


## Dependency versions matter

Crewsaidarr pins its dependencies and is tested to work with those specific versions. If you are installing crewsaidarr directly with pip you should be careful about upgrading or downgrading the python packages that crewsaidarr uses.

In particular, be careful with the packages with pinned versions noted at the end of [crewsaidarr's requirements.in file](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/requirements/requirements.in). These versions are pinned because crewsaidarr is known not to work with the latest versions of these libraries.

