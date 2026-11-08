Every `<name>.yml` here becomes the micromamba environment `<name>` in the
`simstack-pwd-demo-envs` runner image. Bundles that ship their own
`environment.yml` are copied in by `Dockerfile.pwd-envs` under the name SimStack
selects (`pwd-ev-emt`, `pwd-qe`). To add a workflow: add its environment file
(or a COPY line), rebuild with `./scripts/demo.sh build --envs`, and pass the
environment name in the `PWDWorkflow` record. SimStack does not create or
convert environments; it only selects one and runs the function inside it.
