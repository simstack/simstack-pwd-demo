# Pinned source revisions

| Component | Revision |
|---|---|
| simstack-server | `7d04176e13e033ef88cb629f986946b2b811f898` |
| simstack-ui | `b4f6959eccc6cea2eb438283d6e2458738a6708e` |
| python-workflow-definition | `d7b4e68a05758b605041c3385f6514fa008148c9` |
| SimStack Core (Server dependency) | `1ac9382a1c1c6dcf80a13fc9afcf7360854963ba` |

The gitlinks in the parent repository are authoritative. The UI is a separate
top-level submodule, rather than the older UI gitlink in Server. The adapter
environment is locked by `pwd-integration/uv.lock`; Server uses its own lockfile.
QE system binaries are installed from Debian Bookworm (QE 6.7), not Conda.
The QE Python environment adds the bundled parser and OPTIMADE dependencies.
