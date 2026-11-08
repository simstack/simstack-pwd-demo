"""Expand a PWD 0.1.0 graph into individually executed function calls.

Standard library only: the scheduler knows nothing about SimStack, conda or
the originating framework. A caller supplies ``call(node_id, function, kwargs)``;
the SimStack layer passes a coroutine that launches one child task per call.
"""
import asyncio
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path

from pwd_simstack.engine import validate

# PWD's own structural helpers. They build dicts/lists from edges and carry no
# scientific logic, so they run inline in the parent instead of as tasks.
# Semantics match python_workflow_definition.shared.get_dict / get_list.
INLINE = {
    "python_workflow_definition.shared.get_dict": lambda **kw: dict(kw.items()),
    "python_workflow_definition.shared.get_list": lambda **kw: list(kw.values()),
}


@dataclass
class Plan:
    graph: dict
    nodes: dict
    incoming: dict
    order: list
    inputs: dict = field(default_factory=dict)

    @property
    def functions(self):
        return [i for i in self.order if self.nodes[i]["type"] == "function"]

    @property
    def outputs(self):
        return [i for i in self.order if self.nodes[i]["type"] == "output"]


def load(bundle):
    return json.loads((Path(bundle) / "workflow.json").read_text())


def plan(graph, overrides=None):
    nodes, incoming, order = validate(graph)
    overrides = dict(overrides or {})
    names = {n["name"] for n in nodes.values() if n["type"] == "input"}
    unknown = set(overrides) - names
    if unknown:
        raise ValueError(f"Unknown PWD inputs: {sorted(unknown)}")
    inputs = {n["name"]: overrides.get(n["name"], n.get("value"))
              for n in nodes.values() if n["type"] == "input"}
    return Plan(graph, nodes, incoming, order, inputs)


def bundle_hashes(bundle):
    bundle = Path(bundle)
    return {str(p.relative_to(bundle)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(bundle.rglob("*"))
            if p.is_file() and p.suffix in {".py", ".json", ".yml", ".yaml"}
            and "__pycache__" not in p.parts}


def _source(values, edge):
    value = values[edge["source"]]
    port = edge.get("sourcePort")
    return value if port is None else value[port]


def arguments(p, node_id, values):
    """Keyword arguments for one function node, in edge order (as upstream)."""
    return {e["targetPort"]: _source(values, e) for e in p.incoming[node_id]}


async def run(p, call, inline=None):
    """Run every function node as soon as its inputs exist.

    Independent nodes are awaited concurrently, so e.g. the five strained QE
    calculations become five sibling tasks. Returns (outputs, trace).
    """
    inline = INLINE if inline is None else inline
    values = {i: p.inputs[n["name"]] for i, n in p.nodes.items() if n["type"] == "input"}
    pending = set(p.functions)
    running, trace = {}, []

    def ready(i):
        return all(e["source"] in values for e in p.incoming[i])

    try:
        while pending or running:
            progressed = True
            while progressed:  # resolve structural helpers eagerly
                progressed = False
                for i in [i for i in p.order if i in pending and ready(i)]:
                    function = p.nodes[i]["value"]
                    pending.discard(i)
                    if function in inline:
                        values[i] = inline[function](**arguments(p, i, values))
                        trace.append({"id": i, "function": function, "mode": "inline"})
                        progressed = True
                    else:
                        task = asyncio.ensure_future(call(i, function, arguments(p, i, values)))
                        running[task] = i
            if not running:
                if pending:
                    raise ValueError(f"Unreachable PWD nodes: {sorted(pending)}")
                break
            done, _ = await asyncio.wait(running, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                i = running.pop(task)
                values[i] = task.result()  # re-raises the child failure
                trace.append({"id": i, "function": p.nodes[i]["value"], "mode": "task"})
    except BaseException:
        for task in running:
            task.cancel()
        raise
    outputs = {p.nodes[i]["name"]: _source(values, p.incoming[i][0]) for i in p.outputs}
    return outputs, trace
