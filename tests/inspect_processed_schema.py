
import pandas as pd

from config.paths import resolve_path


FILES = {
    "papers": "processed_papers",
    "authors": "processed_authors",
    "topics": "processed_topics",
    "authorships": "processed_authorships",
    "paper_topics": "processed_paper_topics",
    "citations": "processed_citations",
}


def main():

    for name, path_key in FILES.items():

        file_path = resolve_path(path_key)
        df = pd.read_parquet(file_path)

        print("\n" + "=" * 70)
        print(f"DATASET: {name.upper()}")
        print("=" * 70)

        print("\nColumns and data types:")

        for column, dtype in df.dtypes.items():
            print(f"  {column}: {dtype}")

        print("\nFirst record:")

        if not df.empty:
            for column, value in df.iloc[0].items():
                print(f"  {column}: {value}")

        else:
            print("  Dataset is empty.")


if __name__ == "__main__":
    main()
