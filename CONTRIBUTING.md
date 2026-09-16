# Contributing to desktop-klee

Thanks for helping improve this small, Windows-first desktop-pet and desktop-agent architecture.

## Before opening an issue

- Search existing issues and confirm the behavior on the latest release or `main`.
- Do not include API keys, access tokens, private desktop files, or personal data.
- For a bug, include Windows/Python versions and the smallest reproducible steps.

## Development setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
python -m compileall -q main.py src tools
```

The application itself is Windows-oriented, but the core parser and file-safety tests run in CI on Python 3.10–3.12. Keep changes small and preserve the provider-agnostic configuration layer.

## Pull requests

1. Explain the user or maintainer problem being solved.
2. Add or update focused tests for behavior changes.
3. Update the README, `SECURITY.md`, or `ROADMAP.md` when the public behavior or safety boundary changes.
4. Run the commands above before opening the PR.

All PRs are reviewed by the primary maintainer. A passing CI run is required but does not replace human review.

## License and assets

Source code is MIT-licensed. The bundled Klee character assets are third-party fan-art assets and are not covered by the MIT license; contributors should keep code and replaceable assets clearly separated.

