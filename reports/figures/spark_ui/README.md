# Spark UI screenshots

Taken from the Spark History Server, which replays the event logs every run writes to
`spark-events/` (`spark.eventLog.enabled` in `src/spark_session.py`). Times in the UI are
local time (UTC+1); the laptop is Windows 11, 12 cores, 16 GB RAM, PySpark 4.3.0 local mode.

To see them live:

```powershell
$ps = python -c "import pyspark,os;print(os.path.dirname(pyspark.__file__))"
$env:SPARK_HOME = $ps
$env:SPARK_HISTORY_OPTS = "-Dspark.history.fs.logDirectory=file:///C:/Users/IGIRIM~1/Desktop/wikipedia/spark-events"
& "$ps\bin\spark-class.cmd" org.apache.spark.deploy.history.HistoryServer
# then open http://localhost:18080
```

(The short name `IGIRIM~1` avoids the space in the user folder, which breaks the option.)

| File | What it shows |
|---|---|
| `01_history_all_runs.png` | Every Spark run of the project (28), with duration. |
| `02_ingest_jobs.png` | The successful ingest (11 Dec, 18:37 local): its jobs, 16 minutes in total. |
| `03_ingest_stages.png` | Its stages. Stage 2 reads the 117 raw files (57 tasks, **5.6 GiB input, 11 min**) and writes **one shuffle of 5.9 GiB**; stage 4 reads it back and writes the Parquet (4.1 min). |
| `04_ingest_sql_plan.png` | The ingest query plan: text scan of **666,197,446 lines** → filter to our 6 codes (**272,709,889 rows**) → two broadcast anti-joins (namespaces, main pages) → **259,529,055 rows** → a **single Exchange** (repartition by date, edition, hour) → HashAggregate → Sort by title → write **259,529,009 rows**. |
| `05_daily_sql_plan.png` | Daily totals: one Exchange (by edition, date, title), then the per-hour and per-day sums inside partitions; mobile views in the same pass. 233 s. |
| `06_trending_window_sql_plan.png` | Trending score: the window function (`rangeBetween(-3, -1)` over day numbers) and the edition-size floor. 81 s. |
| `07_ingest_executors.png` | The single local executor (12 cores) of the ingest. |
| `08_crashed_run_stages.png` | **The first full run that crashed** (11 Dec, 18:03 local): stage 2 wrote a **6.2 GiB** shuffle, stage 4 read it and wrote **another 6.2 GiB** shuffle (group, then repartition: two shuffles of every row), and stage 7 failed with `TASK_WRITE_FAILED`: the disk was full (13 GB of spill). Compare with `03`: one shuffle instead of two. |
