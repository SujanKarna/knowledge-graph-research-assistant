
from graph.queries import get_dataset_statistics


def main():

    statistics = get_dataset_statistics()

    print("\nKNOWLEDGE GRAPH DATASET STATISTICS")
    print("=" * 40)

    for key, value in statistics.items():
        print(f"{key:15}: {value}")

    print("=" * 40)


if __name__ == "__main__":
    main()
