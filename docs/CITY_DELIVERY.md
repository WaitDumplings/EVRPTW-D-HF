# EVRPTW-D quotas and release assembly across four servers

Four generation servers prepare their assigned cities. The merge server publishes 17,400 valid instances across 11 cities. Each city has a complete CLE and each instance occupies one Parquet file. CVRP, VRPTW and EVRPTW share an instance ID. The public index sorts by city, split, N and instance ID. Public instances include the date, depot, vehicle, nodes and matrices. Production outputs retain the actual sampling seeds, task keys and intermediate receipts.

## 1. Initial release quotas

| Server | City directories | Accepted instances |
|---|---|---:|
| A | chicago, houston | 3,180 |
| B | new-york, phoenix, jacksonville | 4,680 |
| C | los-angeles, philadelphia, san-antonio | 4,770 |
| D | dallas, fort-worth, san-diego | 4,770 |
| Total | 11 cities | 17,400 |

| Size | CS | train | val | test1 | test2 | xs | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cus100 | 10 | 10,000 | 300 | 500 | 500 | 0 | 11,300 |
| Cus500 | 30 | 2,000 | 300 | 500 | 500 | 0 | 3,300 |
| Cus1000 | 40 | 1,000 | 300 | 500 | 500 | 0 | 2,300 |
| Cus2000 | 50 | 0 | 0 | 0 | 0 | 500 | 500 |
| Total | | 13,000 | 900 | 1,500 | 1,500 | 500 | 17,400 |

The ten development cities contribute equal shares to each train, val, test1 and xs cell. Jacksonville accounts for all of test2. Validate every cell separately. A surplus in one city or split cannot offset a shortfall in another.

## 2. Fill a missing slot

The generator draws the candidate multiplier R from an empirical distribution subject to the selected depot's supply limit. The control uses a fixed R = 40. The footprint targets M_target = N × R, but adding whole census tracts can change the final count. Construction can continue if the footprint contains at least N locations and meets all other criteria. Read the actual rejection reason from the ledger. For example, `insufficient_reachable_frontier_capacity` means fewer than N reachable candidates remained. Keep otherwise valid instances even if M falls below M_target.

- Deliver certified instances with intact files directly. If a certified ZIP exists but the Parquet file is missing, export it from that ZIP. Recover the same attempt first after interruptions, disk errors or corruption.
- For a confirmed capacity shortfall, keep the original city, split, N, CS count, depot and exact service date whenever possible. Run the same generator in the prescribed seed order and accept the first instance that passes the original certification checks. Generate customers, orders and stations as usual. Failures may depend on geography, so lowering R or switching to a downtown depot would change the sampling distribution.
- Check the evidence for existing replacements first. Reuse the first certified sample in the original attempt order if the city, split, N, CS count, day type, CLE, generation method and certification match. If an earlier replacement changed the depot or date under the standard stratification rules, verify the record and report the aggregate count. If a depot has fewer than N locations or no admissible empirical R values, keep the date and advance to the next depot in the city's existing stratified order. Declare a slot impossible for the city only after confirming this fixed capacity limit at every depot.
- Keep the original plan, first-round receipts, later attempts and replacement mappings on the generation server. The merge server checks membership against the accepted index.

## 3. Return the metadata package from each server

Check out the GitHub commit specified in the assignment in a separate release directory. Reuse the production Python dependencies. Set `WORK` and `OUTPUT` to the absolute paths of the existing local work and export directories. The original plan and source receipts identify the actual generation version. The initial production reference is `e2cf4825dd6a7c4ecd2cf88bef6cb206908ae50e`. Receipts distinguish the generation version from the version of the release scripts used here.

1. Inventory files by city, split and N. Check first-round certified instances and existing replacements, including those in a separate `supplements/` directory. If only the standard Parquet location is missing, export locally from the accepted Parquet file or compact ZIP.
2. Run `fill` for each city. For a complete city manifest, check the manifest, city binding and instance digests before reusing it. For an unsealed city, start with certified samples. For confirmed capacity gaps, resume at the next deterministic draw and accept the first certified instance. A failed slot and its successful replacement count as one instance. Keep the original plan, attempts and existing replacement mappings on the generation server.
3. Report targets, accepted counts and outstanding exceptions by city, split and N. A formal manifest that passes per-cell quota and duplicate checks is ready for acceptance. The central server counts entries in the public index. Private replacement tables stay on the generation servers. Resume execution errors under their original tasks and retain the reasons for other method or certification failures.
4. Return the local metadata archive, SHA-256 digest, generation and release code versions, output root and total bytes awaiting transfer, including CLEs and instances. This round ends when the metadata package is returned. Keep large files on the generation server until the project lead schedules the transfer.

```bash
python quota_release.py fill --work "$WORK" --output "$OUTPUT" --city "$CITY"
```

If the city is unsealed and a separate replacement workspace already exists, put its mapping in `$WORK/quota-draws/<city>/choices.json` on the generation server or add `--choices /path/to/private-choices.json` to the command above. This private JSON array contains objects in the format below. Use the actual source file from each successful draw. Reuse any Parquet file already in the standard location. For files in `supplements/`, prefer a local export with `python export_output.py --out "$OUTPUT" instance "$EXISTING_PARQUET"`. If only a certified ZIP is available, pass its real path instead. Both options preserve the instance ID.

```json
[{"split":"train","n":500,"slot":17,"plan":"/actual/draw-plan.json","receipt":"/actual/result.json","archive":"/actual/instance.evrp.zip"}]
```

`slot` identifies the original gap. If an existing replacement legitimately used a different depot or date in the same stratum, verify it and add `"reviewed_existing_depot_date_change": true` to the private entry. For other receipt formats, verify the actual generation parameters and certification record before adapting the reader. Never substitute a failed seed or a reconstructed plan for the actual provenance.

### Package the local manifests

In Bash, set `SERVER` to A, B, C or D and set `OUTPUT`. List the three metadata files explicitly to retain the relative paths under `_release/<city>/` that the merge server expects. Include `files.txt` itself as a list of filenames. Leave the CLEs and instances it lists out of the archive.

```bash
(
  set -euo pipefail
  case "$SERVER" in
    A) cities=(chicago houston) ;;
    B) cities=(new-york phoenix jacksonville) ;;
    C) cities=(los-angeles philadelphia san-antonio) ;;
    D) cities=(dallas fort-worth san-diego) ;;
    *) exit 2 ;;
  esac
  files=()
  for city in "${cities[@]}"; do
    for name in index.parquet city.json files.txt; do
      files+=("_release/$city/$name")
      test -s "$OUTPUT/_release/$city/$name"
    done
  done
  archive="$PWD/EVRPTW-D-manifests-$SERVER.tar.gz"
  COPYFILE_DISABLE=1 tar -czf "$archive" -C "$OUTPUT" "${files[@]}"
  sha256sum "$archive"
)
```

Group `_release/<city>/index.parquet` by `split,n` to count instances in each cell. To calculate the server's transfer size, deduplicate the relative paths in each city's `files.txt` and sum `stat().st_size` for the corresponding files under `OUTPUT`. The next two sections cover gap resolution and the subsequent transfer.

### Debug a slot or check receipts without changing them

During production, `scripts/generate_cities.sh` calls `fill` after each city's first export. Automatic replacement has no fixed retry limit. After an interruption, repeat the command to reuse completed capacity rejections and successful draws in the original order. For a single slot, `draw --attempts` specifies the last attempt number to try. Use `seal` to check existing source receipts only.

```bash
python quota_release.py draw --work "$WORK" --output "$OUTPUT" \
  --city "$CITY" --split train --n 500 --slot 17 --attempts 8
```

## 4. Export accepted cities as Hugging Face shards

Each machine reads its existing production outputs. Set `OUTPUT` to the absolute path containing `CLE/`, `instances/` and `_release/`. Set `SHARD` to a separate output directory. In this example, server A handles Chicago and Houston.

```bash
for city in chicago houston; do
  python quota_release.py project --output "$OUTPUT" --out "$SHARD" --city "$city" || exit 1
done
```

This step reads accepted files sequentially and writes the same nodes and matrices in the uniform v2 Parquet format. The source server verifies the original SHA-256 digest and solver input fingerprint. It then reads back the public file and checks the node digest and all four matrix digests. Instance IDs, location order, order attributes, vehicle, date, depot and CLE binding remain unchanged. Original seeds and task keys stay in production. Repeating the command verifies and reuses completed exports. For each city, `$SHARD/_release/<city>/` receives `index.parquet`, `city.json` and `files.txt`. The merge server compares the source index fingerprint with the accepted manifest.

Reserve enough additional disk space for one copy of the public instances. Each city's CLE and source files use hard links on the same filesystem and copies across filesystems. Keep the sources and shards until copying finishes. Treat hard-linked files as read-only.

## 5. Assemble the release on server A

Each generation server prepares its own public shard. The project lead transfers shards B, C and D to A, preserving the relative paths in each city's `files.txt`. Use A's local shard directly. Extract the **four previously accepted original metadata packages** separately under `$ACCEPTED/{A,B,C,D}/_release/<city>/`. Keep the source manifests and the new public shards in separate directories.

```bash
# Bash. Set A, B, C and D to the absolute paths of the public shards on the merge server.
shards=("$A" "$B" "$C" "$D")
accepted=("$ACCEPTED/A" "$ACCEPTED/B" "$ACCEPTED/C" "$ACCEPTED/D")
python quota_release.py merge --shards "${shards[@]}" --accepted-shards "${accepted[@]}" --check-only
python quota_release.py merge --shards "${shards[@]}" --accepted-shards "${accepted[@]}" --out "$RELEASE_DIR"
```

Preflight compares each instance's ID, solver input fingerprint, split, size, CS count and generation parameters with the original manifest. It checks per-cell quotas and global uniqueness. The final merge verifies SHA-256 digests on disk and creates `RELEASE_DIR` atomically. Choose a destination that does not yet exist. Using the same filesystem as the shards allows hard links to save space. Use only the following final directory as the Hugging Face dataset root.

```text
EVRPTW-D-release/
  README.md                    # Default HF configuration is instances, one catalog row per instance
  NOTICE.md
  docs/SOURCES.md
  release.json                 # Generation method, public format, config digests and city CLE bindings
  index.parquet                # 17,400 rows sorted by city, split, n and instance_id
  config/vehicle.json          # Vehicle type, capacity, consumption, SOC, charging and shift
  config/                      # Customer, order and other generation parameters
  parameters/cities/<city>/    # City sources and residential parameters
  CLE/<city>/                  # Complete Stage 1 output, including shared/
  instances/<city>/<split>/Cus<N>/<instance_id>.parquet
```

Find each instance using `path` in the index. Filter by `city`, `split` and `n`. The index records service date, depot, p, initial group count K_seed, realized group count K_geo, R, M_target, M, tract count and both content and file fingerprints. K_seed counts the starting tracts for spatial growth. K_geo counts the final connected components. Each standalone Parquet file supports all three problem views and contains nodes, demand, service durations, time windows, effective charging power, vehicle parameters and four matrices.
