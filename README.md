# tripmate-ai

## Setup

```bash
uv sync
source .venv/bin/activate
uv run python -m tripmate_ai.app
uv run pytest
uv run ruff check .
```

On a fresh clone, copy `sample.env` to `.env` to customize local settings.
Keep reusable code in `src/tripmate_ai/` and experiments in `notebooks/`.
Select the project's `.venv` as your notebook kernel to import `tripmate_ai`.

## Dependencies

Keep direct runtime dependencies in `requirements.txt`. Run
`uv add -r requirements.txt` to add them to the project. The full dependency
tree is recorded in `uv.lock`.
