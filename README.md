# argo-proxy

[![PyPI version](https://img.shields.io/pypi/v/argo-proxy?color=green)](https://pypi.org/project/argo-proxy/)
[![PyPI pre-release](https://img.shields.io/endpoint?url=https://gist.githubusercontent.com/Oaklight/c6a14fa27347321adfed1a01964b17c1/raw/pypi-badge.json)](https://pypi.org/project/argo-proxy/#history)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

**Since 4.0 this package is a migration signpost.** The proxy itself is
[`llm-rosetta-gateway`](https://github.com/Oaklight/llm-rosetta); the Argo
shims, the SSH tunnel and the config migration live in the
[`argo` extension](https://github.com/Oaklight/llm-rosetta-ext-argonne).
`argo-proxy` finds your old `config.yaml` and prints the exact commands:
install the extension, open the tunnel, migrate the config, stop the old
server, start the gateway. `--run` performs the non-interactive steps for you.
The 3.x server stays available at tag
[`v3.3.3`](https://github.com/Oaklight/argo-openai-proxy/tree/v3.3.3).

The gateway serves the same four dialects from one instance:

| API Format | Endpoint |
| --- | --- |
| OpenAI Chat Completions | `/v1/chat/completions` |
| OpenAI Responses | `/v1/responses` |
| Anthropic Messages | `/v1/messages` |
| Google GenAI | `/v1beta/models/{model}:generateContent` |

## Install

```bash
pip install argo-proxy
```

That installs `llm-rosetta` and `llm-rosetta-gateway`; this package is a thin
command on top. The Argo shims are **not** on PyPI; the guide names the
extension index, and the migrated config asks the gateway to install them from
it on start.

## Quick start

```bash
argo-proxy                       # print the migration guide
argo-proxy /path/to/config.yaml  # or name the legacy file
argo-proxy --run                 # install, migrate and start the gateway
argo-proxy --no-tunnel --run     # this host is inside the Argonne network
argo-proxy --show                # print the migrated gateway config
argo-proxy --edit                # edit it in $EDITOR
argo-proxy --host 0.0.0.0 --port 44497 --verbose
argo-proxy --proxy socks5://127.0.0.1:10801 --run
```

The admin panel is at `http://<host>:<port>/admin`.

## Migration

The translation is owned by the extension, not by this package: the proxy
shells out to `llm-rosetta argo migrate`, so there is one implementation to
maintain. `--run`, or the command printed in the guide, merges into the
gateway's one config file, `~/.local/share/llm-rosetta/config.jsonc` on Linux
(mode `0600`); `LLM_ROSETTA_HOME` moves the whole ROOT. A fresh setup is the
same file: `llm-rosetta gateway init` followed by `llm-rosetta argo init` writes
it, models and keys are added in the admin panel, and `llm-rosetta gateway
update` updates the installation.

The legacy search order is the old server's:

1. `./config.yaml`
2. `~/.config/argoproxy/config.yaml`
3. `~/.argoproxy/config.yaml`

| Legacy `config.yaml` | Gateway `config.jsonc` |
| --- | --- |
| `host` / `port` | `server.host` / `server.port` |
| `socket` | `server.socket` |
| `user` | `api_key` on every Argo provider |
| `argo_base_url` | each Argo lane's `base_url` |
| `default_chat_model` | one model entry with the chat, messages and responses lanes |

Once written, the file is yours: `migrate` refuses to replace an existing
output unless `--force` (`argo-proxy --run --force`) is given. The legacy YAML
is only ever read. The model list is not in the legacy file: open the admin
panel, use **Fetch models**, then add the ids.

The commands by hand:

```bash
llm-rosetta ext install argo \
  --index https://github.com/Oaklight/llm-rosetta-ext-argonne/releases/latest/download/index.json

# Off-site only: authenticate once (ANL password + Duo), then open the forward.
llm-rosetta argo tunnel auth
llm-rosetta argo tunnel start
llm-rosetta argo tunnel proxy-url    # socks5://127.0.0.1:10801

llm-rosetta argo migrate config.yaml --proxy socks5://127.0.0.1:10801
llm-rosetta gateway serve --config ~/.local/share/llm-rosetta/config.jsonc
```

`--run` refuses to start unless the tunnel reports `forwarding`, unless you
pass `--no-tunnel` (on-site) or an explicit `--proxy`. It never runs `auth`:
that command asks for a password and Duo approval, so a launcher that ran it
could block under systemd.

## Retiring the old service

Nothing in this package stops a service. Stop the old server once:

```bash
systemctl --user stop argo-proxy    # or: sudo systemctl stop argo-proxy
ss -ltnp | grep ':44497'            # find a stray process instead
```

## NOTICE OF USAGE

The machine or server making API calls to Argo must be connected to the
Argonne internal network, or through the Argo SSH tunnel that the `argo`
extension manages. The software is provided "as is", without any warranties.
By using this software, you accept that the authors, contributors, and
affiliated organizations will not be liable for any damages or issues arising
from its use. You are solely responsible for ensuring the software meets your
requirements.

## Rollback

```bash
pip install "argo-proxy==3.3.3"
```

The 3.x server reads `config.yaml` as before and ignores the gateway config.
Its documentation is the README at that tag.

## Citation

Argo-Proxy uses [LLM-Rosetta](https://github.com/Oaklight/llm-rosetta) for
cross-provider API translation. If you use this translation layer in research,
please cite:

```bibtex
@article{ding2026llm,
  title={LLM-Rosetta: A Hub-and-Spoke Intermediate Representation for Cross-Provider LLM API Translation},
  author={Ding, Peng},
  journal={arXiv preprint arXiv:2604.09360},
  year={2026}
}
```

## Bug Reports and Contributions

Bugs and issues may exist. Please
[open an issue](https://github.com/Oaklight/argo-openai-proxy/issues/new) or
[submit a pull request](https://github.com/Oaklight/argo-openai-proxy/compare).
