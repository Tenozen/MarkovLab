"""The Sidebar: the list of models and the experiment history."""

from tkinter import ttk


class Sidebar(ttk.Frame):
    """Left-hand panel: click a model to select it; reopen past experiments.

    The sidebar never changes the Workspace itself. It *shows* what the
    workspace contains and tells the main window (``app``) what the user
    clicked; the app then decides what to do. Keeping that decision in one
    place (the app) avoids every widget editing the data on its own.
    """

    def __init__(self, parent, app):
        super().__init__(parent, padding=(8, 8, 4, 8))
        self._app = app          # association: we call the app's methods

        # ---- models -----------------------------------------------------
        models_box = ttk.LabelFrame(self, text="Models", padding=6)
        models_box.pack(fill="both", expand=True)
        # The buttons are packed FIRST, at the bottom, so that they stay
        # visible when the window is small; the list takes the rest.
        buttons = ttk.Frame(models_box)
        buttons.pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Button(buttons, text="New model",
                   command=app.start_new_model).pack(side="left")
        ttk.Button(buttons, text="Add example",
                   command=app.add_example_model).pack(side="left", padx=4)
        self._model_tree = ttk.Treeview(models_box, columns=("states",),
                                        height=5, selectmode="browse")
        self._model_tree.heading("#0", text="Name")
        self._model_tree.heading("states", text="States")
        self._model_tree.column("#0", width=200)
        self._model_tree.column("states", width=56, anchor="center")
        self._model_tree.pack(fill="both", expand=True)
        self._model_tree.bind("<<TreeviewSelect>>", self._on_model_clicked)

        # ---- experiment history -------------------------------------------
        history_box = ttk.LabelFrame(self, text="Experiment history",
                                     padding=6)
        history_box.pack(fill="both", expand=True, pady=(8, 0))
        ttk.Label(history_box, text="Double-click to reopen a result.",
                  style="Muted.TLabel").pack(side="bottom", anchor="w", pady=(4, 0))
        buttons = ttk.Frame(history_box)
        buttons.pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Button(buttons, text="Open",
                   command=self._open_selected).pack(side="left")
        ttk.Button(buttons, text="Delete",
                   command=self._delete_selected).pack(side="left", padx=4)
        self._history_tree = ttk.Treeview(
            history_box, columns=("type", "model", "details"), height=8,
            selectmode="browse")
        self._history_tree.heading("#0", text="#")
        self._history_tree.heading("type", text="Type")
        self._history_tree.heading("model", text="Model")
        self._history_tree.heading("details", text="Settings")
        self._history_tree.column("#0", width=36, stretch=False)
        self._history_tree.column("type", width=82, stretch=False)
        self._history_tree.column("model", width=64, stretch=False)
        self._history_tree.column("details", width=74)
        scrollbar = ttk.Scrollbar(history_box, orient="vertical",
                                  command=self._history_tree.yview)
        self._history_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self._history_tree.pack(side="left", fill="both", expand=True)
        self._history_tree.bind("<Double-1>", lambda event: self._open_selected())
        self._history_tree.bind("<Return>", lambda event: self._open_selected())

    # ------------------------------------------------------------------
    def refresh(self, workspace, selected_model):
        """Redraw both lists from the workspace."""
        self._model_tree.delete(*self._model_tree.get_children())
        for model in workspace.list_models():
            self._model_tree.insert("", "end", iid=model.model_id,
                                    text=model.name,
                                    values=(model.number_of_states,))
        if selected_model is not None and \
                self._model_tree.exists(selected_model.model_id):
            self._model_tree.selection_set(selected_model.model_id)
            self._model_tree.see(selected_model.model_id)

        self._history_tree.delete(*self._history_tree.get_children())
        for experiment in reversed(workspace.list_experiments()):  # newest first
            self._history_tree.insert(
                "", "end", iid=experiment.experiment_id,
                text=experiment.experiment_id,
                values=(experiment.DISPLAY_NAME, experiment.model.name,
                        experiment.parameter_summary()))

    def select_experiment(self, experiment_id):
        if self._history_tree.exists(experiment_id):
            self._history_tree.selection_set(experiment_id)
            self._history_tree.see(experiment_id)

    # ------------------------------------------------------------------
    def _on_model_clicked(self, event):
        selection = self._model_tree.selection()
        if not selection:
            return
        # Tkinter also sends this event when *we* select a row in refresh()
        # (the event arrives later, after refresh has finished). Ignoring
        # a click on the model that is already selected stops that echo
        # from starting an endless refresh -> select -> refresh loop.
        current = self._app.selected_model
        if current is not None and current.model_id == selection[0]:
            return
        self._app.select_model_by_id(selection[0])

    def _selected_experiment_id(self):
        selection = self._history_tree.selection()
        return selection[0] if selection else None

    def _open_selected(self):
        experiment_id = self._selected_experiment_id()
        if experiment_id is not None:
            self._app.open_experiment_by_id(experiment_id)

    def _delete_selected(self):
        experiment_id = self._selected_experiment_id()
        if experiment_id is not None:
            self._app.delete_experiment_by_id(experiment_id)
