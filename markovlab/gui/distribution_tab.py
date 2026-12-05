"""DistributionTab: explore pi_k = pi_0 P^k with a slider."""

from tkinter import ttk

from markovlab.experiments import DistributionExperiment
from markovlab.gui import charts
from markovlab.gui.experiment_tab import ExperimentTab
from markovlab.gui.widgets import ChartArea, ResultTable


class DistributionTab(ExperimentTab):
    """Theoretical distribution explorer.

    Pressing "Compute" runs ONE DistributionExperiment, which computes
    pi_0, ..., pi_N once (N vector-matrix products in TransitionMatrix).
    Moving the slider afterwards only *looks up* pi_k and pi_{k-1} in that
    finished experiment (``distribution_at``) and redraws the bars - no
    matrix product is repeated.
    """

    TITLE = "Distribution explorer"
    RUN_LABEL = "Compute π_0 … π_n"
    STEPS_LABEL = "Largest time step N"
    DEFAULT_STEPS = 20
    EXPLANATION = ("Exact probabilities π_k(j) = P(X_k = j | X_0), "
                   "computed as π_k = π_0 P^k. No randomness.")
    PLAY_DELAY_MS = 450

    def _build_results(self, frame):
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=3)
        frame.rowconfigure(3, weight=2)

        self._chart = ChartArea(frame, width=7.0, height=3.6)
        self._chart.grid(row=0, column=0, sticky="nsew")
        charts.show_message(self._chart.axes(),
                            "Choose X_0 and N, then press 'Compute'.\n"
                            "Use the slider to move through the time steps.")
        self._chart.refresh()

        # --- slider row ---------------------------------------------------
        slider_row = ttk.Frame(frame)
        slider_row.grid(row=1, column=0, sticky="ew", pady=(8, 2))
        slider_row.columnconfigure(2, weight=1)
        self._back_button = ttk.Button(slider_row, text="<", width=3,
                                       command=lambda: self._step_by(-1))
        self._back_button.grid(row=0, column=0)
        self._forward_button = ttk.Button(slider_row, text=">", width=3,
                                          command=lambda: self._step_by(1))
        self._forward_button.grid(row=0, column=1, padx=(2, 8))
        self._slider = ttk.Scale(slider_row, from_=0, to=1, orient="horizontal",
                                 command=self._on_slider_moved)
        self._slider.grid(row=0, column=2, sticky="ew")
        self._play_button = ttk.Button(slider_row, text="Play", width=7,
                                       command=self._toggle_play)
        self._play_button.grid(row=0, column=3, padx=(8, 0))
        self._step_label = ttk.Label(slider_row, text="k = –",
                                     style="Heading.TLabel", width=14)
        self._step_label.grid(row=0, column=4, padx=(8, 0))

        self._values_label = ttk.Label(frame, text="", style="Big.TLabel")
        self._values_label.grid(row=2, column=0, sticky="w", pady=(2, 6))

        table_box = ttk.LabelFrame(frame, text="All distributions (click a row "
                                   "to jump to that step)", padding=6)
        table_box.grid(row=3, column=0, sticky="nsew")
        self._table = ResultTable(table_box, height=6)
        self._table.pack(fill="both", expand=True)
        self._table.tree.bind("<<TreeviewSelect>>", self._on_row_clicked)

        self._current_step = None
        self._playing = False
        self._show_placeholder()

    def _show_placeholder(self):
        self._stop_playing()
        self._current_step = None
        charts.show_message(self._chart.axes(),
                            "Choose X_0 and N, then press 'Compute'.\n"
                            "Use the slider to move through the time steps.")
        self._chart.refresh()
        self._table.set_rows([])
        self._values_label.configure(text="")
        self._step_label.configure(text="k = \u2013")
        self._set_slider_enabled(False)

    # --- subclass hooks ----------------------------------------------------
    def _create_experiment(self, model, initial_state, n_steps):
        return DistributionExperiment(model, initial_state, n_steps)

    def show_experiment(self, experiment):
        """Show a finished DistributionExperiment (new or from history)."""
        self._stop_playing()
        self._shown_experiment = experiment
        self._fill_common_settings(experiment)
        labels = experiment.model.state_labels
        n = experiment.n_steps

        # Table of all pi_k (formatting only; the numbers come from the
        # experiment object).
        self._table.set_columns(["k"] + list(labels), [50] + [90] * len(labels))
        rows = []
        for k in range(n + 1):
            pi_k = experiment.distribution_at(k)
            rows.append([k] + ["{:.6f}".format(pi_k[label]) for label in labels])
        self._table.set_rows(rows)

        self._slider.configure(to=max(n, 1))
        self._set_slider_enabled(n > 0)
        self._current_step = None
        # Start at k = 1 so the gray comparison bars are visible at once.
        self.show_step(1 if n >= 1 else 0)

    # --- moving through the steps ----------------------------------------
    def show_step(self, k):
        """Draw pi_k (blue) and pi_{k-1} (gray). Pure look-up, no computing."""
        experiment = self._shown_experiment
        if experiment is None:
            return
        k = max(0, min(int(k), experiment.n_steps))
        if k == self._current_step:
            return
        self._current_step = k
        labels = experiment.model.state_labels
        current_dict = experiment.distribution_at(k)
        current = [current_dict[label] for label in labels]
        previous = None
        if k > 0:
            previous_dict = experiment.distribution_at(k - 1)
            previous = [previous_dict[label] for label in labels]
        charts.draw_distribution(self._chart.axes(), labels, current, previous,
                                 k, experiment.initial_state)
        self._chart.refresh()

        self._slider.set(k)
        self._step_label.configure(text="k = " + str(k) + " of "
                                   + str(experiment.n_steps))
        self._values_label.configure(
            text="π_" + str(k) + " = (" + ",  ".join(
                label + " " + "{:.4f}".format(value)
                for label, value in zip(labels, current)) + ")")
        self._table.select_row(k)

    @property
    def current_step(self):
        return self._current_step

    @property
    def chart(self):
        return self._chart

    def _on_slider_moved(self, value):
        self.show_step(round(float(value)))

    def _on_row_clicked(self, event):
        selection = self._table.tree.selection()
        if selection:
            self.show_step(int(selection[0]))

    def _step_by(self, delta):
        if self._current_step is not None:
            self.show_step(self._current_step + delta)

    def _toggle_play(self):
        if self._playing:
            self._stop_playing()
            return
        experiment = self._shown_experiment
        if experiment is None or experiment.n_steps == 0:
            return
        if self._current_step == experiment.n_steps:
            self.show_step(0)
        self._playing = True
        self._play_button.configure(text="Pause")
        self.after(self.PLAY_DELAY_MS, self._play_next)

    def _play_next(self):
        experiment = self._shown_experiment
        if not self._playing or experiment is None:
            return
        if self._current_step >= experiment.n_steps:
            self._stop_playing()
            return
        self.show_step(self._current_step + 1)
        self.after(self.PLAY_DELAY_MS, self._play_next)

    def _stop_playing(self):
        self._playing = False
        self._play_button.configure(text="Play")

    def _set_slider_enabled(self, enabled):
        for widget in (self._slider, self._back_button, self._forward_button,
                       self._play_button):
            widget.state(["!disabled"] if enabled else ["disabled"])
