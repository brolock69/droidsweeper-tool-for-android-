"""
DroidSweeper - Entry Point
Run this file to launch the application.
"""

import sys
import os

# Ensure the project root is always on sys.path, regardless of where
# the script is invoked from.
ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ui.app import DroidSweeperApp


def main():
    app = DroidSweeperApp()
    app.mainloop()


if __name__ == "__main__":
    main()
