"""argo-proxy — migrate an Argo proxy deployment to llm-rosetta.

Version 4.0 dropped the bespoke proxy server: the proxy is
``llm-rosetta-gateway``, the Argo quirks, tunnel and migration live in the
``argo`` extension, and this distribution prints the commands that move an
old deployment onto the gateway.  The 3.x server remains available at tag
``v3.3.3``.
"""

__version__ = "4.0.1"

__all__ = ["__version__"]
