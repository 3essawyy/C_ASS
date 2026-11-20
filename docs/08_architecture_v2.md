# Architecture v2: Notebook Modules

---

## Table of Contents

1. [Which modules does the notebook have?](#part-1)
2. [How do the modules depend on each other?](#part-2)
3. [What data passes between modules?](#part-3)
4. [What happens when a regex is submitted?](#part-4)
5. [Where do the modules overlap?](#part-5)
6. [How do I change the notebook?](#part-6)

---

<a id="part-1"></a>
## Which modules does the notebook have?

Each code cell is one module. v1 (`architecture.drawio`) follows repo files; v2 follows the cells.
The editable draw.io version is [`architecture_v2.drawio`](architecture_v2.drawio), four pages.

| Cell | Module | Entry point | Internal pieces | Imports |
|------|--------|-------------|-----------------|---------|
| **1** | Setup | none | `apt-get`, `pip` install | n/a |
| **3** | Part 1 | `regex_to_nfa_json` | `_Parser`, `parse`, `NFA`, `build_nfa`, `nfa_to_json` | `string` |
| **5** | Part 2 | `nfa_json_to_min_dfa` | `_eps_closure`, `nfa_json_to_dfa`, `minimize_dfa`, label helpers | `deque` |
| **7** | Drawing | `render_fsm` | `_edges` | `os`, `graphviz` |
| **9** | Glue | `run` | none | `json`, `os` |
| **11** | Input | none | `input()`, print, `display` | `json`, `IPython` |

- Part 2 has two stages inside → `nfa_json_to_min_dfa` = subset construction, then minimize
- Cells 3, 5, 7, 9 only define → cell 11 is the single place anything runs

---

<a id="part-2"></a>
## How do the modules depend on each other?

**What:** cell 9 is the hub; Parts 1, 2 and drawing never call each other.

```mermaid
%%{init: {'theme':'base'}}%%
graph TD
    m_in["Cell 11: Input<br/>input, print, display"]
    m_run["Cell 9: Glue<br/>run"]
    m_p1["Cell 3: Part 1<br/>regex to NFA JSON"]
    m_p2["Cell 5: Part 2<br/>NFA JSON to min DFA JSON"]
    m_vz["Cell 7: Drawing<br/>render_fsm"]
    m_gv["graphviz<br/>installed by Cell 1"]
    m_fs["outputs folder<br/>2 JSON files, 2 PNG files"]

    m_in -->|"regex string"| m_run
    m_run -->|"regex"| m_p1
    m_run -->|"NFA dict, read from file"| m_p2
    m_run -->|"NFA or DFA dict"| m_vz
    m_vz -->|"dot commands"| m_gv
    m_run -->|"writes JSON"| m_fs
    m_vz -->|"writes PNG"| m_fs
    m_run -->|"result dict"| m_in

    classDef entry fill:#1a1a2e,stroke:#e94560,color:#fff
    classDef core fill:#16213e,stroke:#0f3460,color:#fff
    classDef data fill:#0f3460,stroke:#533483,color:#fff
    classDef ext fill:#2d3436,stroke:#6c5ce7,color:#fff
    class m_in entry
    class m_run,m_p1,m_p2,m_vz core
    class m_fs data
    class m_gv ext
```

**Depends on:**
- Glue → Part 1, Part 2, Drawing
- Drawing → graphviz
- Part 1, Part 2 → standard library only

**Implications:**
- Part 2 never imports Part 1 → it accepts any NFA JSON, including a TA's
- Drawing reads only JSON → the same function draws NFAs and DFAs
- Only glue touches files → Parts 1 and 2 stay pure functions

---

<a id="part-3"></a>
## What data passes between modules?

| Between | Data | Shape |
|---------|------|-------|
| **Input → Glue** | regex | `str`, e.g. `a(b\|c)*d` |
| **Inside Part 1** | AST | nested tuples, `("concat", A, B)` |
| **Inside Part 1** | NFA object | `start`, `accept`, ordered `(src, label, dst)` list |
| **Part 1 → Glue** | NFA JSON | dict: `startingState`, `Sx: {isTerminatingState, label: target}` |
| **Glue → Part 2** | NFA JSON | the same dict, re-read from `nfa.json` |
| **Part 2 → Glue** | min DFA JSON | same format, no `ε` keys, values always strings |
| **Glue → Drawing** | FSM JSON | NFA or DFA dict |
| **Drawing → disk** | image | `<name>.png` |

- One JSON format for NFA and DFA → one drawing function and one reader (`_read_fsm`)
- AST and NFA object stay inside cell 3 → other cells never see them

---

<a id="part-4"></a>
## What happens when a regex is submitted?

**Trigger:** the user types a regex into cell 11 and presses Enter.

**Steps:**

```mermaid
%%{init: {'theme':'base'}}%%
sequenceDiagram
    participant U as Cell 11 Input
    participant G as Cell 9 run
    participant A as Cell 3 Part 1
    participant B as Cell 5 Part 2
    participant D as Cell 7 Drawing
    participant F as outputs folder

    U->>G: run(regex)
    G->>A: regex_to_nfa_json(regex)
    alt regex invalid
        A-->>U: RegexError, no files written
    else regex valid
        A->>G: NFA dict
        G->>F: write nfa.json
        G->>D: render_fsm(NFA dict)
        D->>F: write nfa.png
        G->>F: read nfa.json
        G->>B: nfa_json_to_min_dfa(NFA dict)
        B->>G: min DFA dict
        G->>F: write min_dfa.json
        G->>D: render_fsm(min DFA dict)
        D->>F: write min_dfa.png
        G->>U: paths and both dicts
    end
```

**Output:** four files in `outputs/`, printed and displayed by cell 11.

**Failure points:**
- invalid regex → raised inside Part 1, glue writes nothing
- graphviz missing → `nfa.json` exists, no PNG, Part 2 never runs
- `nfa.json` edited by hand → Part 2 follows the edited file

---

<a id="part-5"></a>
## Where do the modules overlap?

**Definition:** Colab runs all cells in one namespace, so a repeated name is shared, not separate.

| Name | Defined in | Differences |
|------|------------|-------------|
| **`EPSILON`** | cells 3, 5, 7 | same value `"ε"` |
| **`_category`** | cells 3, 5 | Part 1 returns words, Part 2 returns `0`, `1`, `2` |

**Implications:**
- Cell 5 runs after cell 3 → Part 1's `bracket()` now calls Part 2's `_category`
- Both versions only get compared for equality → behavior is unchanged
- Checked by running cells 3 and 5 in order → `[a-Z]` and `[z-a]` still rejected

> [!IMPORTANT]
> A new helper named like an old one silently replaces it in every earlier cell.

---

<a id="part-6"></a>
## How do I change the notebook?

**Trigger:** a change to any algorithm, drawing or glue code.

**Steps:**
1. Edit the code cell directly in `Regex_to_DFA.ipynb` (3 = Part 1, 5 = Part 2, 7 = drawing, 9 = glue). There is no `src/` folder and no generator.
2. Keep the first line of each of those cells unchanged (`Part 1: regex`, `Part 2: NFA`, `Draw an FSM`, `Glue code`): `tests/conftest.py` finds the cell by it.
3. Run `python -m pytest tests -q`. The tests load the notebook's cells.
4. Run all cells on Colab once before submitting.

**Output:** the Colab deliverable, edited in place.

**Failure points:**
- reworded first line of a cell → `conftest.py` stops with "expected exactly one notebook cell"
- a helper named like an existing one → it silently replaces it in every earlier cell (see the overlap section)
