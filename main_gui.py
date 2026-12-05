"""Start the MarkovLab graphical application.

    uv run main_gui.py                       (recommended; installs Matplotlib)
    python main_gui.py                       (if Matplotlib is already installed)
    python main_gui.py examples/weather_workspace.json

The text-menu version is still available:  python main.py
"""

import sys


def main():
    # Give a clear message instead of a traceback if something is missing.
    try:
        import tkinter  # noqa: F401  (only checking that it exists)
    except ImportError:
        print("MarkovLab needs Tkinter, which is missing from this Python.\n"
              "Install Python from python.org or with 'uv python install', "
              "or use the text menu:  python main.py")
        return 1
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        print("MarkovLab's graphical version needs Matplotlib.\n"
              "Run it with   uv run main_gui.py   (installs it automatically)\n"
              "or install it with   python -m pip install matplotlib")
        return 1

    # Imported only now, after the checks above.
    from markovlab.gui.app import MarkovLabApp
    from markovlab.json_store import JsonWorkspaceStore

    data_file = sys.argv[1] if len(sys.argv) > 1 else "markovlab_workspace.json"
    app = MarkovLabApp(JsonWorkspaceStore(data_file))
    app.start()
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
