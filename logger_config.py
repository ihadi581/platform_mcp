"""Shared logging configuration for the Apstra MCP server and web application."""

import logging
import os
import sys


_CONFIGURED = False


def setup_logger(name: str, level: str = "INFO") -> logging.Logger:
    """Return a configured logger with a consistent, timestamped format."""
    global _CONFIGURED

    if not _CONFIGURED:
        root = logging.getLogger()
        if not root.handlers:
            handler = logging.StreamHandler(sys.stderr)
            handler.setFormatter(
                logging.Formatter(
                    "%(asctime)s [%(name)s] [%(levelname)s] %(message)s"
                )
            )
            root.addHandler(handler)
        try:
            root.setLevel(getattr(logging, str(level).upper(), logging.INFO))
        except Exception:
            root.setLevel(logging.INFO)
        _CONFIGURED = True

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, str(level).upper(), logging.INFO))
    return logger
