
import argparse
import logging
import subprocess
import sys
from config.paths import resolve_path, PROJECT_ROOT


# --------------------------------------------------
# 2. Pipeline stages
# --------------------------------------------------

DOWNLOAD_SCRIPT = resolve_path("download_script")

VALIDATION_SCRIPT = resolve_path("validation_script")

RELEVANCE_SCRIPT = resolve_path("relevance_script")


# --------------------------------------------------
# 3. Logging
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

logger = logging.getLogger("pipeline")


# --------------------------------------------------
# 4. Check whether stage outputs exist
# --------------------------------------------------

def outputs_ready(keys, nonempty_keys=None):
    """
    Check whether all expected output files exist.

    Some files, such as invalid_papers.jsonl, may
    legitimately be empty.
    """

    nonempty_keys = nonempty_keys or []

    for key in keys:

        path = resolve_path(key)

        if not path.exists():
            logger.info("Missing output: %s", path)
            return False

        if key in nonempty_keys and path.stat().st_size == 0:
            logger.info("Empty output: %s", path)
            return False

    return True


# --------------------------------------------------
# 5. Execute a pipeline stage
# --------------------------------------------------

def run_stage(stage_name, script_path):

    if not script_path.exists():
        raise FileNotFoundError(
            f"{stage_name} script not found: {script_path}"
        )

    logger.info("=" * 60)
    logger.info("STARTING: %s", stage_name)
    logger.info("=" * 60)

    subprocess.run(
        [sys.executable, str(script_path)],
        cwd=PROJECT_ROOT,
        check=True
    )

    logger.info("COMPLETED: %s", stage_name)


# --------------------------------------------------
# 6. Main pipeline
# --------------------------------------------------

def run_pipeline(force=False):

    logger.info("=" * 60)
    logger.info("OPENALEX KNOWLEDGE GRAPH DATA PIPELINE")
    logger.info("=" * 60)

    # ----------------------------------------------
    # Stage 1: OpenAlex collection
    # ----------------------------------------------

    download_outputs = [
        "raw_papers",
        "collection_metadata"
    ]

    download_needed = (
        force
        or not outputs_ready(
            download_outputs,
            nonempty_keys=["raw_papers"]
        )
    )

    download_ran = False

    if download_needed:

        run_stage(
            "OPENALEX DATA COLLECTION",
            DOWNLOAD_SCRIPT
        )

        download_ran = True

    else:
        logger.info(
            "SKIPPED: OpenAlex dataset already exists."
        )

    # ----------------------------------------------
    # Stage 2: Metadata validation
    # ----------------------------------------------

    validation_outputs = [
        "validation_report",
        "invalid_papers"
    ]

    validation_needed = (
        force
        or download_ran
        or not outputs_ready(
            validation_outputs,
            nonempty_keys=["validation_report"]
        )
    )

    validation_ran = False

    if validation_needed:

        run_stage(
            "METADATA VALIDATION",
            VALIDATION_SCRIPT
        )

        validation_ran = True

    else:
        logger.info(
            "SKIPPED: Validation outputs already exist."
        )

    # ----------------------------------------------
    # Stage 3: Relevance assessment
    # ----------------------------------------------

    relevance_outputs = [
        "assessed_papers",
        "relevance_report"
    ]

    relevance_needed = (
        force
        or download_ran
        or validation_ran
        or not outputs_ready(
            relevance_outputs,
            nonempty_keys=[
                "assessed_papers",
                "relevance_report"
            ]
        )
    )

    if relevance_needed:

        run_stage(
            "RELEVANCE ASSESSMENT",
            RELEVANCE_SCRIPT
        )

    else:
        logger.info(
            "SKIPPED: Relevance assessment already exists."
        )

    # ----------------------------------------------
    # Pipeline completed
    # ----------------------------------------------

    logger.info("=" * 60)
    logger.info("PIPELINE COMPLETED SUCCESSFULLY")
    logger.info("=" * 60)

    logger.info("Raw dataset: %s", resolve_path("raw_papers"))
    logger.info(
        "Validation report: %s",
        resolve_path("validation_report")
    )
    logger.info(
        "Assessed papers: %s",
        resolve_path("assessed_papers")
    )
    logger.info(
        "Relevance report: %s",
        resolve_path("relevance_report")
    )


# --------------------------------------------------
# 7. Command-line entry point
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Run the OpenAlex knowledge graph data pipeline."
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Rerun all pipeline stages, including OpenAlex collection."
    )

    args = parser.parse_args()

    try:
        run_pipeline(force=args.force)

    except subprocess.CalledProcessError as error:

        logger.error(
            "Pipeline stopped because a stage failed. Exit code: %s",
            error.returncode
        )

        return 1

    except Exception:
        logger.exception("Pipeline failed.")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
