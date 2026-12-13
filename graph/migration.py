
import os
import subprocess
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DBMS_PATH = Path(os.getenv("LOCAL_NEO4J_DBMS_PATH", ""))
DATABASE = os.getenv("LOCAL_NEO4J_DATABASE", "neo4j")
DUMP_DIR = Path("backups/neo4j")
AURA_URI = os.getenv("AURA_NEO4J_URI")
AURA_USERNAME = os.getenv("AURA_NEO4J_USERNAME")
AURA_PASSWORD = os.getenv("AURA_NEO4J_PASSWORD")


def get_neo4j_admin():
    admin = DBMS_PATH / "bin" / "neo4j-admin.bat"

    if not admin.exists():
        raise FileNotFoundError(
            f"neo4j-admin.bat not found: {admin}"
        )

    return admin


def create_dump():
    admin = get_neo4j_admin()
    DUMP_DIR.mkdir(parents=True, exist_ok=True)

    command = [
        str(admin),
        "database",
        "dump",
        DATABASE,
        f"--to-path={DUMP_DIR.resolve()}",
    ]

    print("Creating Neo4j database dump...")

    subprocess.run(command, check=True)

    dump_file = DUMP_DIR / f"{DATABASE}.dump"

    if not dump_file.exists():
        raise FileNotFoundError("Database dump was not created.")

    print(f"Dump created: {dump_file}")
    print(f"Size: {dump_file.stat().st_size / 1024 / 1024:.2f} MB")

    return dump_file


def upload_to_aura():
    admin = get_neo4j_admin()

    if not all([AURA_URI, AURA_USERNAME, AURA_PASSWORD]):
        raise ValueError("Aura configuration is incomplete.")

    command = [
        str(admin),
        "database",
        "upload",
        DATABASE,
        f"--from-path={DUMP_DIR.resolve()}",
        f"--to-uri={AURA_URI}",
        f"--to-user={AURA_USERNAME}",
        "--to-password",
    ]

    print("Uploading database to Neo4j Aura...")

    subprocess.run(
        command,
        input=AURA_PASSWORD + "\n",
        text=True,
        check=True,
    )

    print("Aura upload command completed.")


def migrate():
    print("=" * 60)
    print("NEO4J CLOUD MIGRATION")
    print("=" * 60)

    create_dump()
    upload_to_aura()

    print("\nMigration process completed.")


if __name__ == "__main__":
    migrate()
