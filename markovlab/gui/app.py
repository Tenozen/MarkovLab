"""MarkovLabApp: the main window of the graphical interface."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from markovlab.examples import build_weather_model
from markovlab.exceptions import MarkovLabError, StorageError
from markovlab.experiments import (DistributionExperiment,
                                   MonteCarloExperiment,
                                   SamplePathExperiment)
from markovlab.gui import style
from markovlab.gui.distribution_tab import DistributionTab
from markovlab.gui.model_tab import ModelTab
from markovlab.gui.monte_carlo_tab import MonteCarloTab
from markovlab.gui.sample_path_tab import SamplePathTab
from markovlab.gui.sidebar import Sidebar
from markovlab.json_store import JsonWorkspaceStore
from markovlab.workspace import Workspace

EXAMPLE_FILE = Path(__file__).resolve().parents[2] / "examples" / "weather_workspace.json"


class MarkovLabApp(tk.Tk):
    """The MarkovLab window: toolbar, sidebar, four tabs and a status bar.

    OOP notes
    ---------
    * INHERITANCE: MarkovLabApp *is a* Tk main window (``tk.Tk``) with
      extra behaviour, just as the tabs below *are* ttk.Frames.
    * It plays the same role as MarkovLabCLI: it holds ONE Workspace and
      ONE JsonWorkspaceStore (association) and is the only place that
      replaces them.
      The domain classes are exactly the ones the text menu uses.
    * COMPOSITION: the window creates its sidebar and tabs in __init__;
      they live and die with the window.
    * The tabs and the sidebar know the app (association) and call its
      small public methods (select_model, register_experiment,
      mark_changed, ...). That keeps "what happens when the data changes"
      in one place instead of scattered over many widgets.
    * POLYMORPHISM: ``open_experiment_by_id`` finds the right tab for an
      experiment's kind and calls ``show_experiment`` - each tab displays
      its own kind of result.
    """

    def __init__(self, store, use_dialogs=True):
        super().__init__()
        self.title("MarkovLab")
        style.configure_styles(self)
        self._choose_window_size()

        self._workspace = Workspace()
        self._store = store
        self._unsaved_changes = False
        self._selected_model = None
        self._busy = False
        # Tests switch dialogs off so that no window waits for a click.
        self._use_dialogs = use_dialogs

        self._build_toolbar()
        self._build_body()
        self._build_status_bar()

        # kind -> the tab that can display it (used for reopening results)
        self._tab_for_kind = {
            SamplePathExperiment.KIND: self.sample_path_tab,
            DistributionExperiment.KIND: self.distribution_tab,
            MonteCarloExperiment.KIND: self.monte_carlo_tab,
        }

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind_all("<Control-s>", lambda event: self.save())
        self.bind_all("<Control-o>", lambda event: self.open_workspace())

    # ------------------------------------------------------------------
    # Building the window
    # ------------------------------------------------------------------
    def _build_toolbar(self):
        bar = ttk.Frame(self, style="Toolbar.TFrame", padding=(8, 6))
        bar.pack(side="top", fill="x")
        ttk.Label(bar, text="MarkovLab", style="Title.TLabel",
                  background="#e8ecf2").pack(side="left", padx=(4, 16))
        self._toolbar_buttons = []
        for text, command in [("New", self.new_workspace),
                              ("Open…", self.open_workspace),
                              ("Save", self.save),
                              ("Save as…", self.save_as),
                              ("Open example data", self.open_example_data)]:
            button = ttk.Button(bar, text=text, style="Toolbar.TButton",
                                command=command)
            button.pack(side="left", padx=2)
            self._toolbar_buttons.append(button)
        self._file_label = ttk.Label(bar, text="", style="Status.TLabel")
        self._file_label.pack(side="right")

    def _build_body(self):
        body = ttk.PanedWindow(self, orient="horizontal")
        body.pack(side="top", fill="both", expand=True)

        self.sidebar = Sidebar(body, self)
        body.add(self.sidebar, weight=0)

        self.notebook = ttk.Notebook(body)
        body.add(self.notebook, weight=1)
        self.model_tab = ModelTab(self.notebook, self)
        self.sample_path_tab = SamplePathTab(self.notebook, self)
        self.distribution_tab = DistributionTab(self.notebook, self)
        self.monte_carlo_tab = MonteCarloTab(self.notebook, self)
        self.notebook.add(self.model_tab, text="Model")
        self.notebook.add(self.sample_path_tab, text="Sample path")
        self.notebook.add(self.distribution_tab, text="Distribution explorer")
        self.notebook.add(self.monte_carlo_tab, text="Monte Carlo")
        self._experiment_tabs = [self.sample_path_tab, self.distribution_tab,
                                 self.monte_carlo_tab]

    def _choose_window_size(self):
        """1380 x 860 on large screens; fill the screen on small ones."""
        self.minsize(1024, 660)
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        if screen_width >= 1420 and screen_height >= 940:
            self.geometry("1380x860")
            return
        self.geometry(str(min(1380, screen_width)) + "x"
                      + str(min(860, screen_height - 60)) + "+0+0")
        try:
            self.state("zoomed")              # Windows: maximise the window
        except tk.TclError:
            pass                              # other systems: keep the size

    def _build_status_bar(self):
        self._status = ttk.Label(self, text="Ready.", style="Status.TLabel",
                                 anchor="w")
        self._status.pack(side="bottom", fill="x")

    # ------------------------------------------------------------------
    # Starting up
    # ------------------------------------------------------------------
    def start(self):
        """Load the data file, or begin with the example weather model."""
        if self._store.exists():
            try:
                self._replace_workspace(self._store.load())
                self.set_status("Loaded " + str(self._store.file_path) + ".")
            except StorageError as error:
                self._replace_workspace(Workspace())
                self.show_error("Could not open the data file", str(error)
                                + "\n\nStarting with an empty workspace.")
        else:
            workspace = Workspace()
            workspace.add_model(build_weather_model())
            self._replace_workspace(workspace)
            self.set_status("Started with the example weather model. "
                            "Use Save to keep your work.")
        self._update_title()

    # ------------------------------------------------------------------
    # Small public interface used by the sidebar and the tabs
    # ------------------------------------------------------------------
    @property
    def workspace(self):
        return self._workspace

    @property
    def selected_model(self):
        return self._selected_model

    @property
    def busy(self):
        return self._busy

    @property
    def has_unsaved_changes(self):
        return self._unsaved_changes

    def select_model(self, model):
        """Make ``model`` the current model in every tab (None = no model)."""
        self._selected_model = model
        self.sidebar.refresh(self._workspace, model)
        if model is None:
            self.model_tab.start_new()
        else:
            self.model_tab.show_model(model)
        for tab in self._experiment_tabs:
            tab.on_model_selected(model)

    def select_model_by_id(self, model_id):
        if self._busy:
            return
        self.select_model(self._workspace.get_model(model_id))

    def start_new_model(self):
        """Show the empty 'new model' form in the Model tab."""
        if self._busy:
            return
        self.model_tab.start_new()
        self.notebook.select(self.model_tab)

    def add_model(self, model):
        """Add a model built by the Model tab and select it."""
        new_id = self._workspace.add_model(model)
        self.mark_changed("Model '" + model.name + "' created.")
        self.select_model(model)
        return new_id

    def add_example_model(self):
        if self._busy:
            return
        existing =[m.name.lower() for m in self._workspace.list_models()]
        name, number = "Weather", 2
        while name.lower() in existing:
            name, number = "Weather " + str(number), number + 1
        self.add_model(build_weather_model(name))
        self.notebook.select(self.model_tab)

    def after_model_deleted(self, name):
        models = self._workspace.list_models()
        self.mark_changed("Model '" + name + "' deleted.")
        self.select_model(models[0] if models else None)

    def register_experiment(self, experiment):
        """Store a finished experiment in the workspace and the history."""
        self._workspace.add_experiment(experiment)
        self.mark_changed(experiment.DISPLAY_NAME + " experiment "
                          + experiment.experiment_id + " finished.")
        self.sidebar.select_experiment(experiment.experiment_id)
        self.model_tab.refresh_lock()

    def open_experiment_by_id(self, experiment_id):
        """Reopen a result from the history in the tab for its kind."""
        if self._busy:
            return
        try:
            experiment = self._workspace.get_experiment(experiment_id)
        except MarkovLabError as error:
            self.set_status(str(error))
            return
        if experiment.model is not self._selected_model:
            self.select_model(experiment.model)
        tab = self._tab_for_kind[experiment.KIND]
        tab.show_experiment(experiment)          # polymorphic call
        self.notebook.select(tab)
        self.sidebar.select_experiment(experiment_id)
        self.set_status("Opened " + experiment.experiment_id + " ("
                        + experiment.DISPLAY_NAME + ").")

    def delete_experiment_by_id(self, experiment_id):
        if self._busy:
            return
        if not self.confirm("Delete experiment",
                            "Delete experiment " + experiment_id + " from the history?"):
            return
        self._workspace.remove_experiment(experiment_id)
        for tab in self._experiment_tabs:
            tab.forget_experiment(experiment_id)
        self.mark_changed("Experiment " + experiment_id + " deleted.")
        self.model_tab.refresh_lock()

    def mark_changed(self, message=None):
        """Something in the workspace changed: refresh lists and title."""
        self._unsaved_changes = True
        self.sidebar.refresh(self._workspace, self._selected_model)
        self._update_title()
        if message:
            self.set_status(message)

    def set_status(self, text):
        self._status.configure(text=text)

    def set_busy(self, busy, message=None):
        """Disable actions that change data while a long run is going on."""
        self._busy = busy
        state = ["disabled"] if busy else ["!disabled"]
        for button in self._toolbar_buttons:
            button.state(state)
        for tab in self._experiment_tabs:
            tab.set_run_enabled(not busy)
        # The other tabs cannot be opened during a run. Otherwise the user
        # could, for example, edit or delete the model that is being
        # simulated before the experiment is stored (and locks the model).
        current_tab = self.notebook.select()
        for tab in self.notebook.tabs():
            if busy and tab != current_tab:
                self.notebook.tab(tab, state="disabled")
            elif not busy:
                self.notebook.tab(tab, state="normal")
        if not busy:
            # Clicks on the model list were ignored during the run; show
            # the model that is really selected again.
            self.sidebar.refresh(self._workspace, self._selected_model)
        self.configure(cursor="watch" if busy else "")
        if message:
            self.set_status(message)

    def confirm(self, title, text):
        if not self._use_dialogs:
            return True
        return messagebox.askyesno(title, text, parent=self)

    def show_error(self, title, text):
        self.set_status("Error: " + text.splitlines()[0])
        if self._use_dialogs:
            messagebox.showerror(title, text, parent=self)

    # ------------------------------------------------------------------
    # Files
    # ------------------------------------------------------------------
    def new_workspace(self):
        if self._busy or not self._may_discard_changes():
            return
        self._replace_workspace(Workspace())
        self._store = JsonWorkspaceStore("markovlab_workspace.json")
        self._update_title()
        self.set_status("New, empty workspace. Create a model or add the example.")
        self.start_new_model()

    def open_workspace(self):
        if self._busy:
            return
        path = filedialog.askopenfilename(
            parent=self, title="Open a MarkovLab workspace",
            filetypes=[("MarkovLab workspace", "*.json"), ("All files", "*.*")])
        if path:
            self.load_from(path)

    def open_example_data(self):
        if not self._busy:
            self.load_from(EXAMPLE_FILE)

    def load_from(self, path):
        """Load a workspace file; the current data stays if loading fails."""
        if not self._may_discard_changes():
            return False
        store = JsonWorkspaceStore(path)
        try:
            workspace = store.load()             # all-or-nothing
        except StorageError as error:
            self.show_error("Could not open the file", str(error))
            return False
        self._store = store
        self._replace_workspace(workspace)
        self._update_title()
        self.set_status("Loaded " + str(store.file_path) + ": "
                        + str(workspace.model_count) + " model(s), "
                        + str(workspace.experiment_count) + " experiment(s).")
        return True

    def save(self):
        if self._busy:
            return False
        return self.save_to(self._store.file_path)

    def save_as(self):
        if self._busy:
            return False
        path = filedialog.asksaveasfilename(
            parent=self, title="Save the workspace as", defaultextension=".json",
            initialfile=self._store.file_path.name,
            filetypes=[("MarkovLab workspace", "*.json")])
        if path:
            return self.save_to(path)
        return False

    def save_to(self, path):
        store = JsonWorkspaceStore(path)
        try:
            store.save(self._workspace)
        except StorageError as error:
            self.show_error("Could not save", str(error))
            return False
        self._store = store
        self._unsaved_changes = False
        self._update_title()
        self.set_status("Saved to " + str(store.file_path) + ".")
        return True

    def on_close(self):
        if self._busy:
            self.set_status("Please wait until the simulation has finished.")
            return
        if self._unsaved_changes and self._use_dialogs:
            answer = messagebox.askyesnocancel(
                "Unsaved changes", "Save your changes before closing?", parent=self)
            if answer is None:
                return
            if answer and not self.save():
                return
        self.update_idletasks()      # finish pending chart redraws first
        self.destroy()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------
    def _replace_workspace(self, workspace):
        self._workspace = workspace
        self._unsaved_changes = False
        for tab in self._experiment_tabs:
            tab.clear_results()
        models = workspace.list_models()
        self.select_model(models[0] if models else None)

    def _may_discard_changes(self):
        if not self._unsaved_changes:
            return True
        return self.confirm("Unsaved changes",
                            "Your unsaved changes will be lost. Continue?")

    def _update_title(self):
        name = self._store.file_path.name
        star = " *" if self._unsaved_changes else ""
        self.title("MarkovLab — " + name + star)
        self._file_label.configure(
            text="File: " + name
            + ("   (unsaved changes)" if self._unsaved_changes else ""))
