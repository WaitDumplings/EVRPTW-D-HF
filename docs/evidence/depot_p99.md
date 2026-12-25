# How the depot travel time threshold was chosen

The full official training split contains 893,428 successful delivery stops across 6,112 routes, 521 station-days and 17 stations. A stop is successful if at least one parcel is marked DELIVERED. Each observation is the directed Station → Dropoff travel time for one stop.

The calculation uses the per-stop travel time table tied to the original matrix SHA-256 digest, joined exactly to the successful-stop cache. There were no missing keys, invalid values or explicit zeros. The statistics below use these derived tables.

| Observation | P50 | P90 | P95 | P97.5 | P99 | P99.5 | P99.9 | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Successful stop | 31.142 | 44.885 | 49.555 | 53.237 | 58.120 | 61.107 | 65.246 | 95.853 |
| Farthest successful stop per route | 35.322 | 49.242 | 54.095 | 57.649 | 63.613 | 67.232 | 76.105 | 95.853 |
| Farthest successful stop per station-day | 46.467 | 62.243 | 67.437 | 68.430 | 76.105 | 76.105 | 93.200 | 95.853 |

Times are in minutes. Each row weights its observations equally, whether stops, routes or station-days. The GEN-TRAIN comparison covers 625,220 successful stops, 4,244 routes, 358 station-days and 14 stations. Its maximum remains 5,445 seconds.

| Threshold source | Seconds | Stops above threshold | Routes above threshold | Station-days above threshold |
| --- | ---: | ---: | ---: | ---: |
| full_pair_p99 | 3487.173 | 8935/893428 (1.000081%) | 138/6112 (2.257853%) | 88/521 (16.890595%) |
| full_route_max_p99 | 3816.778 | 2048/893428 (0.229229%) | 62/6112 (1.014398%) | 42/521 (8.061420%) |
| full_station_day_max_p99 | 4566.300 | 3/893428 (0.000336%) | 2/6112 (0.032723%) | 2/521 (0.383877%) |
| old_gen_train_max | 5445.000 | 1/893428 (0.000112%) | 1/6112 (0.016361%) | 1/521 (0.191939%) |
| full_max | 5751.200 | 0/893428 (0.000000%) | 0/6112 (0.000000%) | 0/521 (0.000000%) |

Exceedance uses a strict greater-than comparison. Linear interpolation of P99 and ties affect the fraction above the threshold. Seven station-days have a maximum of exactly 4,566.3 seconds and two exceed it.

The full training maximum comes from stop `MM` on route `RouteID_6c7f39e4-7a80-4f5d-a713-5049563dbebe` at DLA7 on 2018-08-12. Outbound and return times were both 5751.2 seconds. Among the other stops on that route, which had 123 successful stops in total, the longest outbound time was 2742.8 seconds.

The original analysis stores per-station, metro and station-day statistics in `station_summary.csv`, `metro_summary.csv` and `station_day_max_times.csv`. See `summary.json` for source hashes and verification status.

Tract selection uses the 99th percentile of the farthest successful stop per station-day, 4,566.3 seconds (76.105 minutes), as a reference. A location in a selected tract can exceed this time if it meets road, energy and split eligibility rules. The reference imposes no hard time limit on final customers.

Strictly above the reference were 3/893,428 = 0.0003358% of successful stops. After deduplicating coordinates within station-days, the fraction was 3/891563 = 0.0003365%. These stops span two routes and two station-days. Observations equal to the threshold are retained.

The original analysis records all three exceedances in `exceed_station_day_p99_records.csv`. Report the farthest customer time and number and share of exceedances separately for generated instances. The source rates describe only the reference data.
