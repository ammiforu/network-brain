# Network Brain Workspace Docs

This folder contains workspace-level customizations, agent configurations, and guidelines for GitHub Copilot agents and human contributors.

## Files

- **`../copilot-instructions.md`** — Workspace instructions for Copilot agents; enforces task completion, QA, and commit/push workflows on Python source files.
- **`AGENTS.md`** — Agent modes, capabilities, and expected behaviors for collaborative development.

## Quick Start for Contributors

1. **Read the instructions:** [../copilot-instructions.md](../copilot-instructions.md)
2. **Understand agent scope:** [AGENTS.md](AGENTS.md)
3. **Run tests before commit:** `python3 tests.py`
4. **Push to GitHub:** `git push origin <branch>`

## Project Structure

```
network-brain/
├── src/             # Main Python source code
├── templates/       # Web UI templates
├── static/          # CSS and assets
├── config/          # Configuration (config.yaml)
├── data/            # Scan data and logs
├── tests.py         # Build verification tests
├── requirements.txt # Python dependencies
└── copilot-instructions.md # Workspace-level agent rules
```

## Testing

```bash
python3 tests.py
```

Checks Python syntax, template files, and static assets. All must pass before merging.
