# Contributing to distRA

Thank you for your interest in **distRA**! We welcome contributions to the spatial kernel, CLI/shell, MCP server, documentation, and upcoming Linux distro/GUI layers.

## Development Setup

```bash
git clone https://github.com/gitmuhammedalbayrak/distRA.git
cd distRA
python3 --version  # Python 3.11+ required (zero external dependencies)
```

## Running Tests

Always run the full test suite before opening a pull request:

```bash
python3 -m unittest discover -s tests -v
```

## Design Principles

1. **Zero self-nesting:** No entity may ever contain an entity of the same `NodeType`.
2. **Flat physical storage:** Never introduce nested directories inside `evrak_store/`.
3. **Zero-dependency core:** Keep `distra/` pure Python standard library so it boots cleanly in minimal Linux/QEMU environments.
4. **Tests required:** Every new kernel invariant, CLI flag, or MCP tool must include unit tests.

## Pull Request Process

1. Fork the repository and create a feature branch from `main`.
2. Keep commits focused and descriptive.
3. Ensure `python3 -m unittest discover -s tests -v` passes with zero failures.
4. Fill out the pull request template clearly.
