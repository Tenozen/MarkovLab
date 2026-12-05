# MarkovLab

MarkovLab is a desktop application for building, simulating and exploring **finite-state, discrete-time, time-homogeneous Markov chains**. It is the group project for the course Pemrograman Berorientasi Objek (INF20034, UPH). The emphasis is on object-oriented design; Markov chains are the domain.

The **graphical interface** (Tkinter + Matplotlib) is the main way to use it:

- **Model tab:** create a chain by typing state names and filling in a matrix table. You get live row sums and a heat map of P, and the program refuses any matrix that is not row-stochastic.
- **Sample path tab:** simulate one random path, see the probability of exactly that path, and view it as a timeline.
- **Distribution explorer:** see the exact π_k = π_0 P^k as bars. Drag the slider through time steps k; the bars for step k−1 appear in gray, and a table lists every π_k.
- **Monte Carlo tab:** run R independent simulations, compare the empirical frequencies of X_n with π_n, and watch the **convergence graph** show the law of large numbers as the number of runs r grows.
- **Sidebar:** pick a model by clicking it, and reopen any earlier result from the experiment history.
- **Save / Open:** your models and experiments are stored in one JSON file (no database, no SQL).

The original **text-menu version** (`main.py`) still works and uses exactly the same engine.

### Quick start (Windows, VS Code, uv)

1. Unzip the project (or clone the repository). In VS Code choose **File → Open Folder…** and select the `MarkovLab` folder.
2. Open a terminal (**Terminal → New Terminal**) and run once: `uv sync`
3. Start the program: `uv run main_gui.py`. Then press **Open example data** to load two example models and five finished experiments.
4. Run the tests: `uv run python -m unittest`. The output should end with `OK`.

No `uv` yet? See section 2. Prefer clicking? Double-click **`Start MarkovLab.bat`**. It needs only Python and installs Matplotlib by itself.

---

## 1. What you need

| Requirement | Why | How to get it |
| --- | --- | --- |
| Python 3.9 or newer, with Tkinter | the language and the window toolkit | `uv` installs one automatically (see below). The python.org installer includes Tkinter by default. |
| Matplotlib (version 3.6 or newer) | the charts | installed automatically by `uv` or by `Start MarkovLab.bat`; or by hand with `py -m pip install matplotlib` |

Nothing else is needed: no NumPy code of our own, no SciPy, no database. Matplotlib brings NumPy along as one of its own requirements.

The text menu (`main.py`) and the unit tests of the engine need only Python itself.

## 2. Running MarkovLab on Windows

### Option A – double-click (simplest)

Unzip the project and double-click **`Start MarkovLab.bat`**.

- If `uv` is installed, the launcher runs `uv run main_gui.py`. The first start downloads Matplotlib (and, if needed, a suitable Python) into a private `.venv` folder inside the project. This takes a minute once; later starts are fast.
- Without `uv`, it uses the Python that is already installed (`py`, otherwise `python`). If Matplotlib is missing, the launcher installs it first with `pip install -r requirements.txt`. This needs an internet connection once; later starts are fast.
- If no Python is found at all, the launcher says so and shows where to get it.
- The launcher contains no personal paths, so it works from any folder.
- A console window stays open next to MarkovLab. Any error messages appear there, and the window does not close by itself if something goes wrong.

### Option B – VS Code with uv (recommended for development)

1. **File → Open Folder…** and choose the `MarkovLab` folder (the one containing `main_gui.py`).
2. Open a terminal (**Terminal → New Terminal**, or Ctrl+`) and run once:
   ```powershell
   uv sync
   ```
   This creates `.venv` with Python 3.12 (pinned in `.python-version`) and Matplotlib (pinned in `uv.lock`).
3. Start the graphical application:
   ```powershell
   uv run main_gui.py
   ```
4. To use VS Code's **Run** button or **F5** instead, press Ctrl+Shift+P → *Python: Select Interpreter* → choose the one in `.venv`. Then pick **MarkovLab (graphical)** in the *Run and Debug* panel. The configurations are in `.vscode/launch.json`.

Other useful commands:

```powershell
uv run main.py                         # the text-menu version
uv run main_gui.py examples\weather_workspace.json   # open the example data
uv run python -m unittest              # all tests (160)
```

### Option C – plain Python and pip

```powershell
py -m pip install matplotlib
py main_gui.py
```

### If `uv` is not installed yet

In PowerShell, run the command from uv's official documentation:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

## 3. Using the graphical application

On the first start there is no data file yet, so MarkovLab opens with the **example weather model** (Sunny, Cloudy, Rainy). Your work is saved to `markovlab_workspace.json` in the project folder when you press **Save**. **Open example data** loads `examples/weather_workspace.json`, which holds two models and five finished experiments to look at.

### Window layout

```
+------------------------------------------------------------------------+
| MarkovLab   [New] [Open…] [Save] [Save as…] [Open example data]  File: … |
+------------------+-----------------------------------------------------+
| Models           |  Model | Sample path | Distribution explorer | Monte Carlo |
|  Weather   3     |                                                     |
|  Machine   3     |   (the selected tab)                                |
| [New model]      |
| [Add example]    |                                                     |
|------------------|                                                     |
| Experiment       |                                                     |
| history          |                                                     |
|  E5 Monte Carlo  |                                                     |
|  E4 Distribution |                                                     |
| [Open] [Delete]  |                                                     |
+------------------+-----------------------------------------------------+
| status messages                                                         |
+------------------------------------------------------------------------+
```

- **Click a model** in the sidebar to make it the current model for every tab. You never need to type ids such as M1.
- **Double-click an experiment** in the history (or select it and press *Open*) to reopen its result in the right tab, with its settings filled in.
- Errors appear as a short red message next to the button you pressed. Pop-up windows are used only for files and for confirming deletions.

### Model tab

- **New model:** type a name and the state names separated by commas, press **Set up matrix**, edit the probabilities (`0.25` and `1/4` are both accepted), then press **Create model**. The *row sum* column turns green when a row sums to 1.
- **Editing:** change cells and press **Apply matrix changes**. The whole matrix is replaced at once. If any row is invalid, nothing changes and the message says which row is wrong.
- A model that saved experiments use is **locked**, because its results would no longer match the matrix. Press **Duplicate** to get an editable copy, or delete those experiments first.
- **Save name & description** renames the model; **Delete model** removes it (refused while experiments use it).
- The heat map on the right shows P, with row = from-state and column = to-state.

### Sample path tab

Choose X_0, the number of transitions n and, optionally, a seed. **Simulate path** shows:

- the probability of exactly this path given X_0, together with ln P and log10 P (useful for long paths);
- the path written out, Sunny → Sunny → Cloudy → …;
- a timeline chart: time step k across, state up.

The same seed always gives the same path.

### Distribution explorer

Choose X_0 and the largest time step N, then press **Compute π_0 … π_n**. All distributions are computed **once**. After that:

- the **slider**, the **< >** buttons and **Play** move through k = 0 … N;
- the blue bars show π_k and the **gray bars show π_{k−1}**. At k = 0 there is no previous step, so the gray bars and their legend entry are left out;
- the y-axis is always 0 to 1, so heights can be compared between steps;
- the exact values are shown under the chart and in the table, where clicking a row jumps to that step.

### Monte Carlo tab

Choose X_0, n, the number of independent runs R and, optionally, a seed, then press **Run simulation**. A progress bar moves and the window stays responsive. Two views:

- **Empirical vs theory:** bars of count/R next to the exact π_n, with ±2 standard-error whiskers. The table shows count, empirical value, π_n, |error|, the standard error √(π_n(1−π_n)/R) and |error|/SE.
- **Convergence (law of large numbers):** for r = 1, 2, …, R, the fraction of the first r runs that ended in each state. The **horizontal axis is the number of independent runs r, not the time step**. Dashed lines mark π_n, and the optional shaded band π_n ± 2·SE(r) narrows like 1/√r.

Limits that keep a run to a few seconds: R ≤ 200 000 and R × n ≤ 2 000 000.

## 4. Mathematical conventions (unchanged since Phase 1)

- **Row-stochastic matrix:** P[i][j] = P(X_{k+1} = j | X_k = i). Entries are ≥ 0 and each row sums to 1 (tolerance 10⁻⁹). Rows are never silently renormalised.
- **Row vectors:** π_{k+1} = π_k P, so π_n = π_0 P^n. These are computed by n vector–matrix products, never by forming P^n.
- **The initial state belongs to the experiment, not the model:** π_0 is the point mass on X_0.
- Four different things, never mixed up:
  - **Sample path:** one random realisation x_0, …, x_n.
  - **Path probability:** P(X_1 = x_1, …, X_n = x_n | X_0 = x_0) = ∏ p(x_{k−1}, x_k), a number about that one path.
  - **Theoretical distribution π_n:** exact.
  - **Empirical frequencies:** count/R from R **independent** runs, all starting at the same X_0. They are random.
- Special cases are supported: n = 0, a one-state chain, and transitions with probability 0. A zero-probability transition is never sampled, and a path through one has probability 0 (ln P = −∞).

## 5. Running the tests

```powershell
uv run python -m unittest            # everything: 160 tests
uv run python -m unittest -v         # with test names
python -m unittest                   # engine tests only if Matplotlib/Tkinter are missing
```

The GUI and chart tests are **skipped automatically** when Tkinter, Matplotlib or a screen is not available. The engine tests always run. VS Code's Testing panel (the flask icon) also finds the tests, through `.vscode/settings.json`.

| Test file | Tests | What it checks |
| --- | --- | --- |
| `test_state_space.py` | 10 | label rules, index range |
| `test_transition_matrix.py` | 21 | row-stochastic rule, atomic `set_row`, π_2, π_30, sampling |
| `test_markov_model.py` | 20 | composition, labels, path probability, long-path logs |
| `test_experiments.py` | 18 | abstract base class, template method, the three experiments |
| `test_workspace.py` | 15 | ids, object management, integrity rules |
| `test_json_store.py` | 17 | save/load, 12 kinds of corrupted or inconsistent file |
| `test_cli.py` | 6 | whole text-menu sessions |
| `test_phase3_domain.py` | 20 | number parsing (including too-large numbers), whole-matrix update, duplicate, convergence checkpoints, progress callback, **reading Phase 2 files** |
| `test_charts.py` | 8 | chart functions drawn off-screen (gray bars absent at k = 0, y-axis 0–1, x-axis = runs) |
| `test_gui.py` | 25 | a hidden window driven by the tests: create/edit/lock/delete models, the slider re-uses the computed distributions, Monte Carlo with progress, nothing can be edited during a run, history, save/load |

## 6. Data files and compatibility

- The workspace is a readable JSON file (`"format": "markovlab-workspace"`, `"schema_version": 1`).
- **Files from earlier versions (Phase 2) open unchanged.** Phase 3 only adds an optional `"checkpoints"` list to Monte Carlo results, used for the convergence graph.
- A Monte Carlo experiment saved by Phase 2 has no checkpoints. When you reopen it, the Convergence view explains this, and its settings, including the seed, are filled in. Pressing **Run simulation** repeats it exactly: same counts, now with the convergence graph.
- Phase 2 code can also read Phase 3 files; it ignores the extra field.
- Saving writes a temporary file and then replaces the old one, so a crash cannot leave half a file. Loading is all-or-nothing: if anything in the file is invalid, you get one clear error and your current data stays open.

## 7. Project layout

```
MarkovLab/
├── main_gui.py              start the graphical application
├── main.py                  start the text menu
├── Start MarkovLab.bat      Windows double-click launcher
├── pyproject.toml, uv.lock, .python-version, requirements.txt
├── markovlab/
│   ├── exceptions.py          MarkovLabError and 8 subclasses
│   ├── state_space.py         StateSpace
│   ├── transition_matrix.py   TransitionMatrix
│   ├── markov_model.py        MarkovModel
│   ├── experiments.py         Experiment (abstract) + 3 subclasses
│   ├── workspace.py           Workspace (object manager)
│   ├── json_store.py          JsonWorkspaceStore (JSON persistence)
│   ├── number_parsing.py      reads "0.25", "1/4", ... (shared by CLI and GUI)
│   ├── examples.py            the example weather model
│   ├── cli.py                 MarkovLabCLI (text menu)
│   └── gui/                   the graphical interface
│       ├── app.py               MarkovLabApp (main window)
│       ├── sidebar.py           Sidebar (models + history)
│       ├── model_tab.py         ModelTab
│       ├── experiment_tab.py    ExperimentTab (base of the three below)
│       ├── sample_path_tab.py   SamplePathTab
│       ├── distribution_tab.py  DistributionTab
│       ├── monte_carlo_tab.py   MonteCarloTab
│       ├── widgets.py           ChartArea, ResultTable, MatrixEditor, MessageLabel
│       ├── charts.py            the Matplotlib drawing functions
│       └── style.py             colours and fonts
├── tests/                   unittest suite (+ fixtures/phase2_workspace.json)
├── examples/weather_workspace.json
└── README.md
```

## 8. Known limitations

- Models with more than about 8 states work, but the matrix table needs a wider window, and the heat map prints values only up to 10 states.
- A running Monte Carlo simulation cannot be cancelled. It is limited to a few seconds instead (R × n ≤ 2 000 000). While it runs, the other tabs, Save and Open are disabled.
- States cannot be added to or removed from an existing model; create a new model, or use *Duplicate* for a variation.
- The initial distribution is always a single state X_0.
- Not yet included: stationary distributions, absorbing-state analysis, hitting times, CSV export.
- On very high-resolution Windows displays the window may look slightly soft, because Windows scales it up.
