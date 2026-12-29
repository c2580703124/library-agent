"""Export and verify the SQLite integration package for roles B and C."""
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from .build_sqlite import build

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/BC_recommender_v2_three_levels.zip"


def main():
    required = [
        "data/book_vectors.npy", "data/book_id_map.json", "data/recommend_candidates.npz",
        "data/book_detail_tags.json",
        "data/book_vectors.meta.json", "data/spark_analytics.json",
        "data_pipeline/__init__.py", "data_pipeline/BC_QUICKSTART.md",
        "data_pipeline/catalog.py", "data_pipeline/embedding.py",
        "data_pipeline/recommender.py", "data_pipeline/recall.py", "data_pipeline/detail_tags.py",
        "data_pipeline/standard_topics.py", "data_pipeline/build_topics.py",
        "data_pipeline/demo_recommender.py",
        "data_pipeline/build_embeddings.py", "data_pipeline/test_recommender.py",
        "data_pipeline/schema_v2.sql",
        "shared/__init__.py", "shared/constants.py", "shared/schemas.py",
        "docs/01-data-schema.md", "docs/02-api-contract.md", "docs/03-agent-and-algo-interface.md",
    ]
    covers = sorted((ROOT / "data/recommend/covers").iterdir())
    files = [ROOT / name for name in required]
    files.extend(path for path in covers if path.is_file() and path.suffix.lower() in {".jpg", ".png", ".webp"})
    with TemporaryDirectory(dir=OUTPUT.parent) as staging:
        folder = Path(staging)
        temporary = folder / OUTPUT.name
        seed_database = folder / "library.db"
        # Build a fresh seed database to keep local shelf and chat activity out of the package.
        build(ROOT / "data/recommend", seed_database)
        with ZipFile(temporary, "w", ZIP_DEFLATED) as archive:
            archive.write(seed_database, "data/library.db")
            for path in files:
                archive.write(path, path.relative_to(ROOT).as_posix())
        # Exercise the exact contents independently of repository data and .env.
        with ZipFile(temporary) as archive:
            if archive.testzip() is not None:
                raise ValueError("Zip CRC check failed")
            archive.extractall(folder / "unpacked")
        env = dict(os.environ, PYTHONPATH="", PYTHONUTF8="1", DB_PATH="data/library.db",
                   VECTORS_PATH="data/book_vectors.npy", BOOK_ID_MAP_PATH="data/book_id_map.json",
                   EMBEDDING_API_KEY="", EMBEDDING_BASE_URL="https://api.siliconflow.cn/v1",
                   EMBEDDING_MODEL="BAAI/bge-large-zh-v1.5")
        for args in (
            ("data_pipeline.build_embeddings", "--check"),
            ("data_pipeline.demo_recommender",),
            ("unittest", "data_pipeline.test_recommender", "-v"),
        ):
            subprocess.run([sys.executable, "-m", *args], cwd=folder / "unpacked", env=env, check=True)
        temporary.replace(OUTPUT)
    print(f"PACKAGE_OK {OUTPUT} covers={len(files)-len(required)} bytes={OUTPUT.stat().st_size}")


if __name__ == "__main__":
    main()
