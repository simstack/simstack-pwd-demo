# Pinned source revisions

| Component | Revision |
|---|---|
| simstack-server | `7d04176e13e033ef88cb629f986946b2b811f898` |
| simstack-ui | `b4f6959eccc6cea2eb438283d6e2458738a6708e` |
| python-workflow-definition | `d7b4e68a05758b605041c3385f6514fa008148c9` |
| SimStack Core (server dependency) | `1ac9382a1c1c6dcf80a13fc9afcf7360854963ba` |

- `python-workflow-definition` is a submodule; its gitlink is authoritative.
- `simstack-server` and `simstack-ui` are not public yet, so they are not
  submodules: the revisions above are authoritative, and `./scripts/demo.sh
  sources` checks them out (both folders are ignored by Git). The UI is the
  separate top-level checkout, not the UI submodule inside the server.
- SimStack Core is pinned by the server's `uv.lock`, and by the `platform` extra
  in `pwd-integration/pyproject.toml`.
- The adapter environment is locked by `pwd-integration/uv.lock`.
- Quantum ESPRESSO: the QE image installs Debian Bookworm's package (QE 6.7),
  the locked `qe` extra and the upstream `qe_xml_parser`; the envs image
  installs conda-forge `qe=7.5` from the upstream `environment.yml`.

Source revisions and Python package resolutions are pinned. Base images are
referenced by tag, and Debian and conda-forge packages are resolved at build
time, so builds are not bit-for-bit reproducible.
