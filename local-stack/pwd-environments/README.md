Every `<name>.yml` here becomes the micromamba environment `<name>` in the
`simstack-pwd-demo-envs` Runner image. Bundles that ship their own
`environment.yml` are copied in by `Dockerfile.pwd-envs` under the name SimStack
selects (`pwd-ev-emt`, `pwd-qe`). See
[docs/EXPANDED.md](../../docs/EXPANDED.md#adding-a-workflow) to add a workflow.
