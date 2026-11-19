"""Draw an FSM (NFA or DFA JSON) to a PNG using Graphviz."""

import os

import graphviz

EPSILON = "ε"


def _edges(fsm):
    """Return (start, accepting, ordered states, {(src, dst): [labels]})."""
    states, accepting, merged = [], set(), {}
    for name, body in fsm.items():
        if not isinstance(body, dict):  # e.g. "startingState"
            continue
        states.append(name)
        if body.get("isTerminatingState"):
            accepting.add(name)
        for label, value in body.items():
            if label == "isTerminatingState":
                continue
            targets = [value] if isinstance(value, str) else value
            for t in targets:
                merged.setdefault((name, t), []).append(label)
    start = fsm.get("startingState", "S0" if "S0" in fsm else states[0])
    return start, accepting, states, merged


def render_fsm(fsm, out_path, title=None):
    """Render `fsm` to `<out_path>.png` and return that path."""
    start, accepting, states, merged = _edges(fsm)

    g = graphviz.Digraph(format="png")
    g.attr(rankdir="LR", nodesep="0.5", ranksep="0.8", dpi="150",
           fontname="Helvetica", pad="0.3")
    if title:
        g.attr(label=title, labelloc="t", fontsize="18")
    g.attr("node", fontname="Helvetica", fontsize="14", shape="circle")
    g.attr("edge", fontname="Helvetica", fontsize="12")

    g.node("__start__", label="", shape="point", width="0.1")
    for s in states:
        if s in accepting:
            g.node(s, shape="doublecircle", style="filled", fillcolor="#e8f0fe")
        else:
            g.node(s)
    g.edge("__start__", start)
    for (src, dst), labels in merged.items():
        g.edge(src, dst, label=", ".join(labels))

    out_path = os.path.splitext(out_path)[0] if out_path.endswith(".png") else out_path
    g.render(filename=os.path.basename(out_path),
             directory=os.path.dirname(out_path) or ".", cleanup=True)
    return out_path + ".png"
