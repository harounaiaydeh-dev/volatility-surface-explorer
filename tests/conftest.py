"""Shared test setup."""

import os

# Lets the Qt tests run on machines without a display.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
