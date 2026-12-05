"""SamplePathTab: simulate one random path and show its probability."""

import math
import tkinter as tk
from tkinter import ttk

from markovlab.experiments import SamplePathExperiment, format_probability
from markovlab.gui import charts, style
from markovlab.gui.experiment_tab import ExperimentTab
from markovlab.gui.widgets import ChartArea
from markovlab.number_parsing import parse_whole_number


class SamplePathTab(ExperimentTab):
    """One random realisation X0, X1, ..., Xn and the probability of it."""

    TITLE = "Sample path"
    RUN_LABEL = "Simulate path"
    DEFAULT_STEPS = 20
    EXPLANATION = ("Simulates ONE random history of the chain and computes "
                   "the probability of exactly that history, given X_0.")

    # --- subclass hooks --------------------------------------------------
    def _build_extra_settings(self, frame):
        ttk.Label(frame, text="Random seed (optional)").grid(row=0, column=0,
                                                             sticky="w")
        self._seed_entry = ttk.Entry(frame, width=14)
        self._seed_entry.grid(row=1, column=0, sticky="w")
        ttk.Label(frame, text="Same seed → same path.",
                  style="Muted.TLabel").grid(row=2, column=0, sticky="w")

    def _build_results(self, frame):
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)

        text_box = ttk.LabelFrame(frame, text="Result", padding=8)
        text_box.grid(row=0, column=0, sticky="ew")
        # A read-only Text widget wraps long paths; the scrollbar helps
        # when n is large.
        self._path_text = tk.Text(text_box, height=8, wrap="word", relief="flat",
                                  background=style.PANEL, padx=8, pady=6,
                                  font=style.text_font())
        scrollbar = ttk.Scrollbar(text_box, orient="vertical",
                                  command=self._path_text.yview)
        self._path_text.configure(yscrollcommand=scrollbar.set)
        self._path_text.pack(side="left", fill="x", expand=True)
        scrollbar.pack(side="right", fill="y")
        self._path_text.tag_configure("heading", font=style.heading_font())
        self._path_text.tag_configure("muted", foreground=style.MUTED_TEXT)
        self._path_text.tag_configure("big", font=style.text_font(13))

        self._chart = ChartArea(frame, width=7.0, height=3.4)
        self._chart.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        self._show_placeholder()

    def _show_placeholder(self):
        self._set_text([("Choose the settings and press 'Simulate path'.", "muted")])
        charts.show_message(self._chart.axes(), "The path will be drawn here.")
        self._chart.refresh()

    def _create_experiment(self, model, initial_state, n_steps):
        seed = parse_whole_number(self._seed_entry.get(), "The seed",
                                  allow_blank=True)
        return SamplePathExperiment(model, initial_state, n_steps, seed=seed)

    def show_experiment(self, experiment):
        """Display a finished SamplePathExperiment (new or from history)."""
        self._shown_experiment = experiment
        self._fill_common_settings(experiment)
        self._seed_entry.delete(0, "end")
        self._seed_entry.insert(0, str(experiment.seed))

        path = list(experiment.path)
        n = experiment.n_steps
        log10 = experiment.log_probability / math.log(10)
        if n == 0:
            probability_line = "P = 1   (a path with no transitions is certain)\n"
        else:
            probability_line = (
                "P = " + format_probability(experiment.probability)
                + "      ln P = " + "{:.4f}".format(experiment.log_probability)
                + "      log10 P = " + "{:.4f}".format(log10) + "\n")
        parts = [
            ("Probability of exactly this path, given X_0 = "
             + experiment.initial_state + "\n", "heading"),
            (probability_line, "big"),
            ("= the product of the " + str(n) + " transition probabilities "
             "along the path. This is not the probability of ending in "
             + path[-1] + " (that is π_n - see the Distribution tab).\n\n",
             "muted"),
            ("Path  (" + experiment.experiment_id + ", n = " + str(n)
             + ", seed " + str(experiment.seed) + ")\n", "heading"),
            ("  →  ".join(path), None),
        ]
        self._set_text(parts)
        charts.draw_path(self._chart.axes(), experiment.model.state_labels, path)
        self._chart.refresh()

    # --- helpers -----------------------------------------------------------
    def _set_text(self, parts):
        self._path_text.configure(state="normal")
        self._path_text.delete("1.0", "end")
        for text, tag in parts:
            self._path_text.insert("end", text, tag)
        self._path_text.configure(state="disabled")

    def result_text(self):
        return self._path_text.get("1.0", "end")

    def set_seed(self, text):
        self._seed_entry.delete(0, "end")
        self._seed_entry.insert(0, text)
