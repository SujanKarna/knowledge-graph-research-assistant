
from agent.tools import research_tools


def main():

    print("Available research assistant tools:")
    print("=" * 50)

    for tool in research_tools:
        print(f"\nName: {tool.name}")
        print(f"Description: {tool.description}")

        print("Arguments:")
        print(tool.args)


if __name__ == "__main__":
    main()
