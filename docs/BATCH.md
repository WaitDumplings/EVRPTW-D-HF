# Generate cities on four servers and merge the results

Each machine starts with an empty working directory. It prepares public inputs, fits household counts, builds the CLE, generates instances and exports the results for its assigned cities. Each city has its own residential reference set, fitted thresholds and imputed charging power, even when cities share a server. Each machine can cache the public Amazon order catalog and national or state downloads.

| Server | Cities | Preregistered slots |
|---|---|---:|
| A | Chicago, Houston | 3,180 |
| B | New York, Phoenix, Jacksonville | 4,680 |
| C | Los Angeles, Philadelphia, San Antonio | 4,770 |
| D | Dallas, Fort Worth, San Diego | 4,770 |
| Total | 11 cities | 17,400 |

Each of the ten development cities contributes 1,590 instances. Training quotas for Cus100, Cus500 and Cus1000 are 1,000, 200 and 100 respectively. Each size also has 30 validation and 50 Test1 instances per city. Cus2000 contributes only 50 XS instances per city. Jacksonville contributes 500 Test2 instances at each of the first three sizes and no other splits. The four sizes use 10, 30, 40 and 50 external charging stations respectively. See [quotas and design rationale](METHOD.md).

## Start each server

Use the same Git commit, Python 3.11, system `osmium-tool` and dependencies from `requirements.txt` on every server. Start with fresh working and output directories. Run the commands in Bash and replace the last argument with the server letter.

```bash
export WORK=/data/Maojie/EVRPTW_DB/city-v2-work
export OUTPUT=/data/Maojie/EVRPTW_DB/city-v2-output
export WORKERS=2 CLE_WORKERS=1 SOURCE_WORKERS=2
bash scripts/generate_cities.sh A
```

All servers can start at the same time. By default, each builds one city's CLE at a time. Increase `CLE_WORKERS` to build several cities in parallel. `WORKERS` controls the number of instance processes per city. Each process loads its own road network and order catalog. To resume, use the same commands and directories. The original tasks, seeds and failure reasons remain available. Chicago's first slot also uses the newly built local CLE.

Keep both `city-v2-work/` and `city-v2-output/` on each server. The former contains certified ZIP archives and the attempt ledger. The latter contains local CLEs, solver instances and slot receipts.

## Deliver completed cities

After each city export, the batch script runs `quota_release.py fill`. Each slot counts its first certified instance. Existing replacements are reused. Slots with insufficient candidate capacity receive new seeds until filled. If production outputs already exist, you can run `fill` for that city alone. Each server first returns the small manifests. After the merge server checks them, the project lead arranges transfer of the large files. See [quotas, replacement reuse, manifest packaging and merging](CITY_DELIVERY.md).

Keep `merge_dataset.py` for audits of the original plan. It aggregates all first-round slots and their status.
