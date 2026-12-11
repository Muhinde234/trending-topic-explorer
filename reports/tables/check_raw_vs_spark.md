# Check: one raw hourly file counted without Spark

File `pageviews-20261209-180000.gz` (Wednesday 9 December 2026, 18:00 UTC), read line by line
in plain Python with the same rules written again independently: keep the codes `xx` and
`xx.m`, percent-decode titles (`+` kept), drop the edition's namespaces and main page. Compared
with the Spark hourly Parquet for the same date and hour.

| Edition | Views, plain Python | Views, Spark | Difference | Articles, Python / Spark |
|---|---|---|---|---|
| English | 7,998,520 | 7,998,520 | 0 | 1,630,690 / 1,630,690 |
| French | 719,428 | 719,428 | 0 | 263,480 / 263,480 |
| Swahili | 1,776 | 1,776 | 0 | 1,207 / 1,207 |

Second check, `related()`: the correlation between Eamonn Holmes and Ruth Langsford computed
in Spark from sums (r = 0.984) and recomputed in pandas from dense hourly series with every
hour filled in (r = 0.984) agree.
