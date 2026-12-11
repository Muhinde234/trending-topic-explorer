"""One way to get a SparkSession, on the course machines or on a laptop."""
import os
import sys
from pathlib import Path


def get_spark(app="a2-group3", memory=None):
    """Use the course helper bda.spark() when it is on the path, else a local session.

    Set BDA_LABS to the course repository's labs folder to use bda.py.
    """
    memory = memory or os.environ.get("SPARK_MEMORY", "6g")
    labs = os.environ.get("BDA_LABS")
    if labs:
        sys.path.append(labs)
    try:
        import bda
        return bda.spark(app, memory=memory)
    except ImportError:
        pass

    # On Windows, Hadoop needs winutils.exe and hadoop.dll from %HADOOP_HOME%\bin (README).
    if os.name == "nt":
        home = os.environ.get("HADOOP_HOME", r"C:\hadoop")
        if not Path(home, "bin", "winutils.exe").exists():
            raise RuntimeError(f"winutils.exe not found in {home}\\bin: see 'Spark on Windows' "
                               "in the README, or set HADOOP_HOME")
        os.environ["HADOOP_HOME"] = home
        os.environ["PATH"] = str(Path(home, "bin")) + os.pathsep + os.environ["PATH"]

    # Spark's Python workers must use this same Python.
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)
    from pyspark.sql import SparkSession

    builder = (SparkSession.builder.appName(app)
               .master(os.environ.get("SPARK_MASTER", "local[*]"))
               .config("spark.driver.memory", memory)
               .config("spark.sql.session.timeZone", "UTC")
               .config("spark.sql.shuffle.partitions", os.environ.get("SPARK_SHUFFLE", "16"))
               # write only the partitions a job touches, keep the others
               .config("spark.sql.sources.partitionOverwriteMode", "dynamic"))
    root = Path(__file__).resolve().parent.parent
    events = Path(os.environ.get("SPARK_EVENTS", root / "spark-events"))
    events.mkdir(exist_ok=True)
    # shuffle and spill files in the project, one folder per run, not in the shared %TEMP%:
    # cleaning up after a crashed run (they can reach 13 GB) can then never delete the files
    # of another Spark that is still running, such as the dashboard's
    scratch = Path(os.environ.get("SPARK_LOCAL_DIR", root / "spark-tmp")) / f"{app}-{os.getpid()}"
    scratch.mkdir(parents=True, exist_ok=True)
    builder = (builder.config("spark.eventLog.enabled", "true")
               .config("spark.eventLog.dir", events.resolve().as_uri())
               .config("spark.local.dir", str(scratch)))
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark
