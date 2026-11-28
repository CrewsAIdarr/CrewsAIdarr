"""LiteLLM-shaped facade (compat surface).

The litellm wrapper implementation (``LazyLiteLLM`` proxy + litellm-shaped
shim dataclasses and exceptions) lives in
:mod:`crewsaidarr.helpers.llms.litellm_compat`; this module re-exports the
:data:`litellm` proxy so the rest of crewsaidarr can keep importing
``from crewsaidarr.llm import litellm`` unchanged.
"""

from crewsaidarr.helpers.llms.litellm_compat import litellm

__all__ = ["litellm"]
