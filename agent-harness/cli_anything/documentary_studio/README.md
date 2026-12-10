# cli-anything-documentary-studio

Agent-native CLI and interactive REPL for **Documentary Studio AI**, implemented to the **CLI-Anything** PEP 420 namespace package standard (`cli_anything.documentary_studio`).

## Install
```bash
pip install -e agent-harness/
```

## Quick Usage
```bash
# Enter interactive REPL
cli-anything-documentary-studio

# Or run structured JSON commands for AI agents
cli-anything-documentary-studio --json system health
cli-anything-documentary-studio --json project list
```

See `skills/cli-anything-documentary-studio/SKILL.md` for full agent usage documentation and `agent-harness/cli_anything/documentary_studio/tests/TEST.md` for subprocess E2E verification results.
