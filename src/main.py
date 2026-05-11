"""
Entry point module that connects the agent orchestration to the CLI.

This minimal module imports and delegates to the agent module for the main execution.
It serves as the interface for running the test suite via: python -m src.main
"""

from .agent import main

if __name__ == "__main__":
    main()
