# PWD adapter

Imports Python Workflow Definition (PWD) static DAGs into SimStack II.

- `pwd_simstack/engine.py` runs a whole PWD graph in a child process
  (single-task mode). In expanded mode, `graph.py`, `environments.py` and
  `call.py` schedule and launch the individual PWD functions, and `nodes.py`
  (`expand`, `pwd_function`) creates one SimStack task per function.
- SimStack nodes are in `pwd_simstack/nodes.py` and `pwd_simstack/datasets.py`;
  the standalone CLI is `pwd-demo` (`pwd_simstack/cli.py`).
- `bundles/ev-emt` is a separate lightweight ASE EMT example; the arithmetic and
  Quantum ESPRESSO bundles come from the `python-workflow-definition` submodule.
  QE fixes are made only in a prepared copy, and the bundle hashes are recorded
  in the reports.

See the [repository README](https://github.com/simstack/simstack-pwd-demo/blob/main/README.md)
for the quick starts and
[docs/INTEGRATION.md](https://github.com/simstack/simstack-pwd-demo/blob/main/docs/INTEGRATION.md)
for how the adapter works.
