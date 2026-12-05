"""Entry point: run MarkovLab from the command line.

    python main.py                         uses markovlab_workspace.json
    python main.py examples/weather_workspace.json
"""

import sys

from markovlab.cli import MarkovLabCLI
from markovlab.json_store import JsonWorkspaceStore

DEFAULT_DATA_FILE = "markovlab_workspace.json"


def main():
    if len(sys.argv) > 1:
        data_file = sys.argv[1]
    else:
        data_file = DEFAULT_DATA_FILE
    application = MarkovLabCLI(JsonWorkspaceStore(data_file))
    application.run()


# This block runs only when the file is started directly, not when it is
# imported (Kalb ch. 12, "Testing with __name__").
if __name__ == "__main__":
    main()
