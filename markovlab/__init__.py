"""MarkovLab: build, simulate and analyse finite-state Markov chains.

The package is organised in small modules, one main class per file
(the style used in Irene's Module 08 and Kalb, chapter 4):

    exceptions.py         custom exception classes
    state_space.py        StateSpace         - the ordered set of state labels
    transition_matrix.py  TransitionMatrix   - the row-stochastic matrix P
    markov_model.py       MarkovModel        - one named chain (S, P)
    experiments.py        Experiment (abstract) and its three subclasses
    workspace.py          Workspace          - manages many models and experiments
    json_store.py         JsonWorkspaceStore - saves/loads a workspace as JSON
    examples.py           a ready-made weather model
    cli.py                MarkovLabCLI       - the text menu (the only user-facing class)
"""
