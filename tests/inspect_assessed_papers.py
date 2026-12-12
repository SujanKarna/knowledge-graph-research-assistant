
import json

from config.paths import resolve_path


def inspect_dataset():

    file_path = resolve_path("assessed_papers")

    if not file_path.exists():
        raise FileNotFoundError(
            f"Assessed dataset not found: {file_path}"
        )

    print(f"Dataset: {file_path}")

    with file_path.open("r", encoding="utf-8") as file:
        first_record = json.loads(file.readline())

    print("\nAvailable fields:")

    for key, value in first_record.items():

        print(f"\n{key}: {type(value).__name__}")

        if isinstance(value, dict):
            print("  Nested fields:", list(value.keys()))

        elif isinstance(value, list):
            print("  Number of items:", len(value))

            if value:
                print("  First item:")
                print(
                    json.dumps(
                        value[0],
                        indent=2,
                        ensure_ascii=False
                    )[:1000]
                )

        else:
            print("  Value:", str(value)[:300])


if __name__ == "__main__":
    inspect_dataset()
