# PWD adapter

See [the complete local setup and demo guide](../local-stack/README.md).

The engine runs PWD static DAGs in child processes. SimStack wrappers live in
`pwd_simstack/nodes.py`. `bundles/ev-emt` is a separate lightweight ASE example;
the arithmetic and Quantum ESPRESSO bundles come from the adjacent upstream
`python-workflow-definition` checkout. Runtime QE fixes are made only in a
prepared copy, with hashes recorded in execution reports.
