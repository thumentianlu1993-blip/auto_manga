import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str = "UMA Manga"
    version: str = "0.1.0"

    @property
    def data_dir(self) -> Path:
        return Path(os.environ.get("UMA_MANGA_DATA_DIR", "projects"))

    @property
    def database_path(self) -> Path:
        return self.data_dir / "uma_manga.db"


settings = Settings()
