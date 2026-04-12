# Network Brain — Agent Modes & Capabilities

## Overview

Network Brain uses Copilot agents to accelerate development: from feature implementation and debugging to refactoring and documentation. This file describes agent behavior expectations and how to invoke them effectively.

## Agent Expectations

All agents working in this repository are bound by the workspace instructions (`../copilot-instructions.md`). Key principles:

### 1. Complete Tasks End-to-End
- **Do not stop mid-work.** Finish the requested task, or provide a concrete blocking reason.
- **Example:** "Implement function X" → implement, test, commit, push. Not: implement only, then ask for next step.

### 2. Plan & Track Progress
- Use the todo list tool before making substantive edits.
- Update the plan as work progresses.
- If blocked, indicate the step number and root cause.

### 3. Run QA Before Committing
- Run `python3 tests.py` after changes.
- Include test output (pass/fail) in commit message or follow-up report.
- Do not commit unless tests pass or a documented fix plan is provided.

### 4. Commit & Push
- Write clear, descriptive commit messages (e.g., "Implement X: add Y to function" or "Refactor: simplify Z logic").
- Push to the remote (GitHub) after commit.
- If the repo has no remote, initialize a private repo autonomously (if `gh` is available) or provide exact push commands.

## Agent Types

### Default Agent (Main Conversation)
- Applies to all file types and topics.
- Bound by `copilot-instructions.md` when editing Python (`src/**/*.py`, `tests.py`).
- Expected to complete end-to-end workflows (implement, test, commit, push).

### Subagents (Specialized Tasks)
- May be invoked for specific, narrow tasks (e.g., codebase exploration, research, isolated refactoring).
- Still bound by commit and push rules if they produce code changes.
- Return a single final report; cannot be interacted with further mid-task.

## Example Prompts

### Implement a Feature
```
Implement a new function `parse_subnet_devices()` in src/discovery.py.
It should:
1. Accept a subnet string (e.g., "192.168.1.0/24")
2. Return a list of discovered Device objects
3. Use the existing scanner logic

Run tests, commit "Add parse_subnet_devices()", and push.
```

**Expected:** Feature implemented, tests pass, commit pushed to GitHub within a single agent turn.

### Fix a Bug
```
Fix the issue in src/llm.py where API calls timeout.
- Root cause: timeout is 5 seconds, but Ollama API can be slow.
- Solution: increase timeout to 30 seconds with a user-configurable option.

Run tests, commit "Fix: increase LLM timeout to 30s", and push.
```

**Expected:** Root cause identified, fix applied, tests pass, pushed.

### Refactor & Document
```
Refactor src/analyzer.py to improve clarity.
Keep behavior identical; add docstrings to all public methods.
Run tests, commit "Refactor: add docstrings to analyzer", and push.
```

**Expected:** Code refactored, tests pass (behavior unchanged), pushed.

## When to Provide Blocking Feedback

If an agent reports one of these, acknowledge and provide next steps:

- **Missing credentials:** (e.g., GitHub CLI not authenticated)
  - Agent should list exact setup commands or manual alternatives.
  - You provide credentials or confirm setup.

- **Unsafe operation:** (e.g., dropping a database, deleting files)
  - Agent should describe the operation and ask for explicit approval.
  - You confirm or deny.

- **External approval required:** (e.g., code review, API quota limits)
  - Agent should document the pending approval and provide the exact command to resume.
  - You provide approval or reschedule.

- **Test suite fails:** (e.g., new code breaks existing tests)
  - Agent should provide root cause and fix plan.
  - You decide: apply fix, skip commit, or modify requirements.

## How to Invoke

### In Chat
```
@copilot Implement X, run tests, commit, and push.
```

### Example Multi-Step Task
```
@copilot

1. Add a new table `audit_logs` to the database schema (src/models.py).
2. Create a function `log_event()` in src/analyzer.py that writes to audit_logs.
3. Hook `log_event()` into the discovery scan workflow.
4. Run tests and push.

Timeline: expect completion in a single turn.
```

## Integration with Other Tools

- **GitHub Issues:** Link commits to issues with `#123` in commit message.
- **GitHub PRs:** Agent does not create PRs autonomously; human creates PR after push.
- **CI/CD Pipelines:** Network Brain does not have CI yet; tests are local (`python3 tests.py`).

## Questions?

Refer to:
- [../copilot-instructions.md](../copilot-instructions.md) — rules binding all agents.
- [../README.md](../README.md) — project overview.
- Individual module docstrings in `src/` — implementation details.
