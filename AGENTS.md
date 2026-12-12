# Repository Guidelines

## Project Structure

This repository contains Spec Kit tooling and the AI-Driven Engineering (AIDE) extension. There is no application source, test suite, or asset directory yet.

- `.agents/skills/speckit-*/SKILL.md` defines the instructions for each Codex skill.
- `.specify/extensions/aide/` contains the extension manifest, command instructions, and documentation templates.
- `.specify/scripts/powershell/` holds workflow scripts. Shared functions live in `common.ps1`.
- `.specify/templates/` provides starting points for specifications, plans, and tasks. The project constitution in `.specify/memory/constitution.md` still contains placeholders.

## Development Commands

Run these commands in PowerShell from the repository root. There is no application build or local server command.

- `./.specify/scripts/powershell/check-prerequisites.ps1 -Help` lists the available workflow checks.
- `./.specify/scripts/powershell/check-prerequisites.ps1 -Json -RequireSpec -RequireTasks` checks the active feature’s prerequisites before implementation. Run it after creating the feature specification, plan, and task list.
- `git diff --cached --check` checks staged changes for whitespace errors and conflict markers.

## Style and Naming

Use four spaces for PowerShell indentation and two spaces for YAML. Name PowerShell functions with verb-noun pairs such as `Get-RepoRoot`. Use lowercase, hyphenated filenames such as `create-item.md`. When renaming an AIDE command, update its entry in `extension.yml` and check the corresponding skill for stale references.

## Testing Guidelines

No automated test framework or coverage threshold is configured. For script changes, exercise both a successful run and a missing prerequisite in a disposable feature branch. Check the exit code and confirm that successful `-Json` output parses with `ConvertFrom-Json`. For template changes, inspect a generated document for missing sections or unexpected placeholders.

## Commits and Pull Requests

The sole commit uses a short imperative subject. Follow that pattern, for example `Clarify AIDE roadmap instructions`. In pull requests, describe the affected workflow, link any related issue or specification, and list the checks you ran. Include a sample of generated output when its format changes.