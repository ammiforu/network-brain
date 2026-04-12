---
name: copilot-instructions
description: "Workspace-level Copilot instructions for Network Brain: ensure agents finish tasks end-to-end, run verification/QA, and commit/push changes or create a private repo when none exists."
applyTo: ["src/**/*.py", "tests.py", "setup.py"]
---

# Copilot Instructions — Network Brain

Purpose
- Provide a small, enforceable set of workspace instructions for agents editing or augmenting this repository.

Scope
- Default: apply to agent-driven changes across the repository. If you want a narrower scope (only certain folders or file types), reply to this file with the desired `applyTo` globs.

Rules
- **Complete Tasks**: Finish the requested task end-to-end. Do not stop mid-work unless a blocking issue prevents progress (missing credentials, external approvals, or unsafe operations). If blocked, explain the blocker, the attempted steps, and a minimal next-step list.
- **Plan First**: Use the todo list tool (or equivalent) to outline steps before making substantive edits. Update the plan as work progresses.
- **Prefer Small, Focused Changes**: Keep edits minimal and targeted; avoid unrelated refactors.
- **Use apply_patch for Edits**: When editing existing files, prefer the `apply_patch` workflow with minimal context lines. New files may be created directly.
- **Verification & QA**: Run the repository's test suite and any relevant linters after changes. At minimum run:
  - `python3 tests.py`
  - run any project-provided linters or formatters
  Include test output (pass/fail) in the report. If tests fail, provide a root-cause analysis and a concrete fix plan.
- **Commit & Push**: Create a clear commit with a descriptive message and push to the repository remote.
  - If the workspace is not a git repository, initialize one (`git init`), commit, and attempt to create a private remote using the GitHub CLI if available (`gh repo create <name> --private --source=. --remote=origin --push`). If `gh` is not available or unauthenticated, instruct the user with exact commands to create a private repo and push.
- **Safe Side-Effects**: Before running external commands that modify remote state (creating repos, pushing, installing packages), send a one-line preamble describing the action.
- **Transparent Reporting**: After each major step (draft, save, test, commit, push), provide a concise progress update and final status. Include any errors verbatim and proposed fixes.
- **Token Efficiency**: Do not waste tokens on unnecessary information. Show only essential details:
  - Omit verbose explanations; be direct and concise.
  - Skip filler acknowledgments ("Sounds good", "I will now", "Let me think").
  - Only include error messages, code snippets, and results that are relevant to the task.
  - For long output, summarize: if tests produce 100 lines, show pass/fail + 2–3 key failures. Full output available on request.
  - No repetition: don't restate unchanged plans or previously provided context.
  - Prefer bullets and code blocks over prose when possible.
  - Example: Instead of "I will now read the file to understand its structure", just read and act.

## Available Skills

The following specialized skills are installed in `.github/skills/` and will be automatically loaded by Copilot when relevant:

| Skill | When to Load | Use Case |
|-------|-------------|----------|
| **product-architect** | When building product roadmaps, writing PRDs, planning MVPs, doing security audits, creating financial models, or strategic planning | Complete product development system with 31 agents and 23 frameworks |
| **zola-ai-solana** | When implementing blockchain features, DeFi agents, Telegram/Twitter bots, or Solana integration | Autonomous DeFi agent architecture with secure wallet management and cluster switching |
| **jdb-mcp-debugging** | When debugging Java applications, inspecting runtime state, or analyzing execution flow | Java debugging via JDB-MCP with breakpoint setting and variable inspection |
| **save-article** | When archiving web articles or managing content for knowledge bases | Web article saving and formatting for Obsidian vaults |

## Skill Loading Rules

- **Auto-Detection**: Copilot will automatically detect requests that match skill descriptions and load the appropriate skill
- **No Manual Invocation Needed**: Skills are self-contained; users do not need to explicitly request them
- **Multi-Skill**: Multiple skills may load for complex requests (e.g., product design + security = product-architect + jdb-mcp for testing)

Acceptance Criteria
- The task is complete with passing tests or an explicit, documented plan to fix failing tests.
- A commit exists that contains the change and was pushed, or a documented, reproducible push plan is provided.

Examples (prompts to the agent)
- "Implement X, run tests, commit and push. If repo has no remote, create a private GitHub repo and push."
- "Refactor function Y; keep changes minimal; run `python3 tests.py`; commit with message 'Refactor Y — keep behavior' and push."

Questions for maintainers
- Should these rules apply to all edits or only to agent-driven changes to `src/` and `tests/`? Reply with desired `applyTo` globs.
- Preferred remote host (GitHub, GitLab, other) and whether agent has credentials (or the `gh` CLI) to create private repos autonomously.

If you'd like, I can now:
- run the tests and try to commit & push this file, or
- adjust the `applyTo` scope based on your preference.
