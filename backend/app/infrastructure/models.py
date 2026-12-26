"""The trained models, loaded once at start-up. Without them the written rules still work."""

from pathlib import Path

from hemoscope_ml.predict import Screens

LOADERS = {"screens": Screens}


def load_all(folder: Path) -> dict[str, object]:
    return {name: load(folder / name) for name, load in LOADERS.items() if (folder / name).is_dir()}
