# tripmate-ai

## Setup

```bash
uv sync
source .venv/bin/activate
uv run app.py
uv run pytest
uv run ruff check .
```

On a fresh clone, copy `sample.env` to `.env` to customize local settings.
Select the project's `.venv` as the kernel for notebooks in `notebooks/`.

## Dependencies

Keep direct runtime dependencies in `requirements.txt`. Run
`uv add -r requirements.txt` to add them to the project. The full dependency
tree is recorded in `uv.lock`.
