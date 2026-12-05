"""ExperimentTab: what the three experiment tabs have in common."""

from tkinter import ttk

from markovlab.exceptions import MarkovLabError, NotFoundError
from markovlab.gui.widgets import MessageLabel
from markovlab.number_parsing import parse_whole_number


class ExperimentTab(ttk.Frame):
    """Base class of SamplePathTab, DistributionTab and MonteCarloTab.

    This mirrors the domain: just as every Experiment has a model, an
    initial state X0 and a number of steps n, every experiment tab has a
    "Settings" panel with the current model, an X0 drop-down, an n field
    and a Run button. That shared part is written once, here.

    How a subclass fills in the rest (the same TEMPLATE METHOD idea as
    Experiment.run in the domain):

        _build_extra_settings(frame)   extra input fields (seed, R, ...)
        _build_results(frame)          charts and tables on the right
        _create_experiment(model, x0, n)   build the domain object
        show_experiment(experiment)    display a finished experiment

    ``run_experiment`` below calls these in a fixed order. Each tab
    therefore only writes what is special about it.

    The tab never computes probabilities: it builds an Experiment object,
    asks it to ``run()``, and displays what the object returns.
    """

    TITLE = "Experiment"
    RUN_LABEL = "Run"
    STEPS_LABEL = "Number of transitions n"
    DEFAULT_STEPS = 10
    EXPLANATION = ""

    def __init__(self, parent, app):
        super().__init__(parent, padding=12)
        self._app = app                 # association with the main window
        self._model = None
        self._shown_experiment = None
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        settings = ttk.Frame(self, width=270)
        settings.grid(row=0, column=0, sticky="nsw", padx=(0, 14))
        self._build_settings(settings)

        results = ttk.Frame(self)
        results.grid(row=0, column=1, sticky="nsew")
        self._build_results(results)

    # ------------------------------------------------------------------
    # The shared "Settings" panel
    # ------------------------------------------------------------------
    def _build_settings(self, frame):
        ttk.Label(frame, text=self.TITLE, style="Title.TLabel").pack(anchor="w")
        if self.EXPLANATION:
            ttk.Label(frame, text=self.EXPLANATION, style="Muted.TLabel",
                      wraplength=260, justify="left").pack(anchor="w", pady=(2, 8))

        box = ttk.LabelFrame(frame, text="Settings", padding=10)
        box.pack(fill="x")
        box.columnconfigure(0, weight=1)

        ttk.Label(box, text="Model").grid(row=0, column=0, sticky="w")
        self._model_label = ttk.Label(box, text="(none selected)",
                                      style="Heading.TLabel")
        self._model_label.grid(row=1, column=0, sticky="w", pady=(0, 8))

        ttk.Label(box, text="Initial state X_0").grid(row=2, column=0, sticky="w")
        self._initial_state_box = ttk.Combobox(box, state="readonly", width=22)
        self._initial_state_box.grid(row=3, column=0, sticky="ew", pady=(0, 8))

        ttk.Label(box, text=self.STEPS_LABEL).grid(row=4, column=0, sticky="w")
        self._steps_box = ttk.Spinbox(box, from_=0, to=10000, increment=1,
                                      width=10)
        self._steps_box.set(str(self.DEFAULT_STEPS))
        self._steps_box.grid(row=5, column=0, sticky="w", pady=(0, 8))

        extra = ttk.Frame(box)
        extra.grid(row=6, column=0, sticky="ew")
        extra.columnconfigure(0, weight=1)
        self._build_extra_settings(extra)

        self._run_button = ttk.Button(box, text=self.RUN_LABEL,
                                      style="Accent.TButton",
                                      command=self.run_experiment)
        self._run_button.grid(row=7, column=0, sticky="ew", pady=(10, 0))

        self._message = MessageLabel(frame, wraplength=260)
        self._message.pack(anchor="w", pady=(10, 0), fill="x")

    def _build_extra_settings(self, frame):
        """Hook: subclasses add their own input fields here."""
        pass

    def _build_results(self, frame):
        raise NotImplementedError

    def _create_experiment(self, model, initial_state, n_steps):
        raise NotImplementedError

    def show_experiment(self, experiment):
        raise NotImplementedError

    # ------------------------------------------------------------------
    # Reacting to the main window
    # ------------------------------------------------------------------
    def on_model_selected(self, model):
        """Called by the app when the user selects another model."""
        self._model = model
        if model is None:
            self._model_label.configure(text="(none selected)")
            self._initial_state_box.configure(values=[])
            self._initial_state_box.set("")
            return
        self._model_label.configure(text=model.name)
        labels = list(model.state_labels)
        self._initial_state_box.configure(values=labels)
        if self._initial_state_box.get() not in labels:
            self._initial_state_box.set(labels[0])

    # ------------------------------------------------------------------
    # Running (fixed sequence; the subclass fills in the steps)
    # ------------------------------------------------------------------
    def run_experiment(self):
        self._message.clear()
        try:
            if self._model is None:
                raise NotFoundError("Select a model in the list on the left first.")
            n_steps = parse_whole_number(self._steps_box.get(), self.STEPS_LABEL)
            experiment = self._create_experiment(
                self._model, self._initial_state_box.get(), n_steps)
            self._execute(experiment)            # experiment.run() inside
            self._app.register_experiment(experiment)
        except MarkovLabError as error:
            # Validation happens in the domain; we only show its message.
            self._message.show_error(str(error))
            return
        self.show_experiment(experiment)
        self._message.show_success("Saved in the history as "
                                   + experiment.experiment_id + ".")

    def _execute(self, experiment):
        """Run the experiment. MonteCarloTab overrides this for progress."""
        experiment.run()

    def set_run_enabled(self, enabled):
        """Grey out the Run button while another simulation is running."""
        self._run_button.state(["!disabled"] if enabled else ["disabled"])

    def clear_results(self):
        """Forget the displayed result (e.g. after loading another file)."""
        self._shown_experiment = None
        self._message.clear()
        self._show_placeholder()

    def forget_experiment(self, experiment_id):
        """Clear the display if it shows an experiment that was deleted."""
        shown = self._shown_experiment
        if shown is not None and shown.experiment_id == experiment_id:
            self.clear_results()

    def _show_placeholder(self):
        """Hook: subclasses show 'nothing yet' messages in their charts."""
        pass

    # ------------------------------------------------------------------
    # Helpers for subclasses
    # ------------------------------------------------------------------
    def _fill_common_settings(self, experiment):
        """Put an old experiment's settings back into the input fields."""
        self._initial_state_box.set(experiment.initial_state)
        self._steps_box.set(str(experiment.n_steps))

    @property
    def message(self):
        return self._message

    def set_inputs(self, initial_state=None, n_steps=None):
        """Fill the shared inputs (used by tests and the screenshot script)."""
        if initial_state is not None:
            self._initial_state_box.set(initial_state)
        if n_steps is not None:
            self._steps_box.set(str(n_steps))
