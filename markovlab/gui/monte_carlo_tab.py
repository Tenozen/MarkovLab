"""MonteCarloTab: many independent runs compared with the exact pi_n."""

import tkinter as tk
from tkinter import ttk

from markovlab.experiments import MonteCarloExperiment
from markovlab.gui import charts
from markovlab.gui.experiment_tab import ExperimentTab
from markovlab.gui.widgets import ChartArea, ResultTable, wrap_to_width
from markovlab.number_parsing import parse_whole_number


class MonteCarloTab(ExperimentTab):
    """Run R independent paths from X0 and compare where they end with pi_n.

    Two views of one MonteCarloExperiment:
      * Comparison  - empirical frequencies of X_n next to pi_n (bars + table)
      * Convergence - the running frequency after r = 1, 2, ..., R runs,
                      i.e. the Law of Large Numbers in action. The x-axis
                      is the number of runs r, NOT the time step k.
    """

    TITLE = "Monte Carlo"
    RUN_LABEL = "Run simulation"
    DEFAULT_STEPS = 10
    DEFAULT_RUNS = 1000
    EXPLANATION = ("Simulates R independent paths of n transitions from the "
                   "same X_0 and records only where each one ends.")

    # --- subclass hooks --------------------------------------------------
    def _build_extra_settings(self, frame):
        ttk.Label(frame, text="Number of independent runs R").grid(
            row=0, column=0, sticky="w")
        self._runs_box = ttk.Spinbox(frame, from_=1,
                                     to=MonteCarloExperiment.MAX_REPLICATES,
                                     increment=100, width=10)
        self._runs_box.set(str(self.DEFAULT_RUNS))
        self._runs_box.grid(row=1, column=0, sticky="w", pady=(0, 8))
        ttk.Label(frame, text="Random seed (optional)").grid(row=2, column=0,
                                                             sticky="w")
        self._seed_entry = ttk.Entry(frame, width=14)
        self._seed_entry.grid(row=3, column=0, sticky="w")
        ttk.Label(frame, text="R × n may be at most "
                  + "{:,}".format(MonteCarloExperiment.MAX_TOTAL_STEPS) + ".",
                  style="Muted.TLabel").grid(row=4, column=0, sticky="w")
        self._progress = ttk.Progressbar(frame, mode="determinate", maximum=100)
        self._progress.grid(row=5, column=0, sticky="ew", pady=(8, 0))

    def _build_results(self, frame):
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        views = ttk.Notebook(frame)
        views.grid(row=0, column=0, sticky="nsew")
        self._views = views

        # --- Comparison view ---------------------------------------------
        comparison = ttk.Frame(views, padding=6)
        comparison.columnconfigure(0, weight=1)
        comparison.rowconfigure(0, weight=3)
        comparison.rowconfigure(2, weight=1)
        views.add(comparison, text="Empirical vs theory")
        self._comparison_chart = ChartArea(comparison, width=7.0, height=3.4)
        self._comparison_chart.grid(row=0, column=0, sticky="nsew")
        self._summary_label = ttk.Label(comparison, text="", style="Big.TLabel",
                                        wraplength=640, justify="left")
        self._summary_label.grid(row=1, column=0, sticky="ew", pady=6)
        wrap_to_width(self._summary_label)
        self._table = ResultTable(comparison, height=5)
        self._table.grid(row=2, column=0, sticky="nsew")
        self._table.set_columns(
            ["State", "Count", "Empirical", "Theory π_n",
             "|Error|", "Std. error", "|Error| / SE"],
            [100, 80, 95, 95, 85, 85, 90])

        # --- Convergence view --------------------------------------------
        convergence = ttk.Frame(views, padding=6)
        convergence.columnconfigure(0, weight=1)
        convergence.rowconfigure(0, weight=1)
        views.add(convergence, text="Convergence (law of large numbers)")
        self._convergence_chart = ChartArea(convergence, width=7.0, height=3.8)
        self._convergence_chart.grid(row=0, column=0, sticky="nsew")
        options = ttk.Frame(convergence)
        options.grid(row=1, column=0, sticky="w", pady=(6, 0))
        self._show_band = tk.BooleanVar(value=True)
        self._log_scale = tk.BooleanVar(value=True)
        ttk.Checkbutton(options, text="Show ±2 standard-error band",
                        variable=self._show_band,
                        command=self._redraw_convergence).pack(side="left")
        ttk.Checkbutton(options, text="Logarithmic r axis",
                        variable=self._log_scale,
                        command=self._redraw_convergence).pack(side="left", padx=12)
        explanation = ttk.Label(convergence, style="Muted.TLabel",
                  justify="left",
                  text="Each line is the fraction of the first r runs that "
                  "ended in that state. The dashed line is the exact π_n; "
                  "the band π_n ± 2·√(π_n(1-π_n)/r) "
                  "narrows like 1/√r.")
        explanation.grid(row=2, column=0, sticky="ew", pady=(4, 0))
        wrap_to_width(explanation)

        self._show_placeholder()

    def _show_placeholder(self):
        for chart in (self._comparison_chart, self._convergence_chart):
            charts.show_message(chart.axes(), "Choose the settings and press "
                                "'Run simulation'.")
            chart.refresh()
        self._table.set_rows([])
        self._summary_label.configure(text="")

    def _create_experiment(self, model, initial_state, n_steps):
        runs = parse_whole_number(self._runs_box.get(), "The number of runs R")
        seed = parse_whole_number(self._seed_entry.get(), "The seed",
                                  allow_blank=True)
        return MonteCarloExperiment(model, initial_state, n_steps, runs,
                                    seed=seed)

    def _execute(self, experiment):
        """Run with a progress bar while keeping the window responsive.

        No threads: the experiment calls our small ``progress`` function
        every 1% of the runs; it moves the bar and lets Tkinter process
        waiting events (repaint, mouse) with ``update()``. Meanwhile the
        app is marked busy, so buttons that would change the data are
        disabled until the run is finished.
        """
        def progress(done, total):
            self._progress["value"] = 100.0 * done / total
            self.update()

        experiment.set_progress_callback(progress)
        self._app.set_busy(True, "Simulating " + "{:,}".format(experiment.replicates)
                           + " paths ...")
        try:
            experiment.run()
        finally:
            experiment.set_progress_callback(None)
            self._app.set_busy(False)
            self._progress["value"] = 0

    def show_experiment(self, experiment):
        """Display a finished MonteCarloExperiment (new or from history)."""
        self._shown_experiment = experiment
        self._fill_common_settings(experiment)
        self._runs_box.set(str(experiment.replicates))
        self._seed_entry.delete(0, "end")
        self._seed_entry.insert(0, str(experiment.seed))

        labels = experiment.model.state_labels
        rows = experiment.comparison_rows()      # computed by the domain
        empirical = [row[2] for row in rows]
        theoretical = [row[3] for row in rows]
        standard_errors = [row[5] for row in rows]
        charts.draw_comparison(self._comparison_chart.axes(), labels, empirical,
                               theoretical, standard_errors,
                               experiment.replicates, experiment.n_steps)
        self._comparison_chart.refresh()

        table_rows = []
        for label, count, emp, pi, error, se in rows:
            ratio = "–" if se == 0 else "{:.2f}".format(error / se)
            table_rows.append([label, count, "{:.4f}".format(emp),
                               "{:.4f}".format(pi), "{:.4f}".format(error),
                               "{:.4f}".format(se), ratio])
        self._table.set_rows(table_rows)
        self._summary_label.configure(
            text=experiment.experiment_id + ":  R = " + "{:,}".format(experiment.replicates)
            + " runs of n = " + str(experiment.n_steps) + " transitions from "
            + experiment.initial_state + "  (seed " + str(experiment.seed) + ").   "
            "Largest |error| = " + "{:.4f}".format(experiment.max_absolute_error())
            + ".  Empirical values are random; π_n is exact.")
        self._redraw_convergence()

    def _redraw_convergence(self):
        experiment = self._shown_experiment
        if experiment is None:
            return
        ax = self._convergence_chart.axes()
        if not experiment.has_convergence_data:
            charts.show_message(
                ax, "This experiment was saved by an older MarkovLab version\n"
                "without convergence data. Its settings (including the seed)\n"
                "are filled in on the left: press 'Run simulation' to repeat it\n"
                "exactly and see the convergence graph.")
        else:
            labels = experiment.model.state_labels
            runs = experiment.convergence_runs()
            bands = None
            if self._show_band.get():
                bands = {label: [experiment.standard_error(label, r) for r in runs]
                         for label in labels}
            charts.draw_convergence(ax, labels, runs,
                                    experiment.convergence_frequencies(),
                                    experiment.theoretical_probabilities(),
                                    bands=bands, log_scale=self._log_scale.get())
        self._convergence_chart.refresh()

    # --- used by tests and the screenshot script ---------------------------
    def set_runs_and_seed(self, runs, seed):
        self._runs_box.set(str(runs))
        self._seed_entry.delete(0, "end")
        if seed is not None:
            self._seed_entry.insert(0, str(seed))

    def show_convergence_view(self):
        self._views.select(1)

    @property
    def convergence_chart(self):
        return self._convergence_chart

    @property
    def comparison_table(self):
        return self._table
