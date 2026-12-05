"""The graphical interface of MarkovLab (Phase 3): Tkinter/ttk + Matplotlib.

Files, from the bottom up:

    style.py              colours and fonts in one place
    charts.py             plain functions that draw on a Matplotlib Axes
                          (no Tkinter here, so they can be tested headless)
    widgets.py            small reusable widgets: ChartArea, ResultTable,
                          MessageLabel, MatrixEditor
    sidebar.py            Sidebar: model list and experiment history
    model_tab.py          ModelTab: create / edit / delete models
    experiment_tab.py     ExperimentTab: base class of the three tabs below
    sample_path_tab.py    SamplePathTab
    distribution_tab.py   DistributionTab (slider explorer)
    monte_carlo_tab.py    MonteCarloTab (comparison + convergence)
    app.py                MarkovLabApp: the main window that ties it together

The GUI contains no Markov chain mathematics. Every number it shows comes
from the domain classes (MarkovModel, the Experiment subclasses) that the
text menu also uses. See OOP_STUDY_GUIDE.md, section "The GUI layer".
"""
