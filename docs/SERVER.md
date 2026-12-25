# Single-instance acceptance task for a server agent

Use the [four-server generation plan](BATCH.md) for production. This page describes how to reproduce just the first Chicago slot with the new method.

Give the agent the repository URL, the full Git commit for this delivery and a writable data directory, along with the following task.

Check out the specified commit and use Python 3.11, `requirements.txt` and the system `osmium-tool`. Validate one Chicago / train / Cus100 instance. Download the public sources, fit household counts and quality thresholds using Chicago's own residential records, then build the Chicago environment and use the first registered slot. Reuse caches and outputs from the same version where available. Run every command from the repository root.

```bash
set -euo pipefail
WORK=/data/evrptwd-work
OUTPUT=/data/evrptwd-output
python pipeline.py --work "$WORK" sources --city chicago --workers 2
python pipeline.py --work "$WORK" stage1 --city chicago --workers 2
python pipeline.py --work "$WORK" prepare-city --city chicago
python pipeline.py --work "$WORK" plan --city chicago
python pipeline.py --work "$WORK" stage2 --city chicago --split train --n 100 --limit 1 --workers 1

F="$WORK/instances/chicago/train/Cus100/instance0001.evrp.zip"
OUT=$(mktemp -d "$WORK/chicago-cus100-check.XXXXXX")
python pipeline.py --work "$WORK" restore "$F" --out "$OUT/restored"
python export_output.py --out "$OUTPUT" cle --work "$WORK" --city chicago
FILE=$(python export_output.py --out "$OUTPUT" instance "$OUT/restored")
python export_output.py --out "$OUTPUT" plot "$FILE" --dest "$OUT/chicago-cus100.png"
python export_output.py verify-instance "$FILE" --restored "$OUT/restored" | tee "$OUT/solver-check.json"
```

If the first slot fails or lacks a route witness, report the reason from `$WORK/ledger/chicago/train/Cus100/instance0001/result.json` and keep the original seed.

From that same Parquet file, verify 1 depot, 100 customers, 10 charging stations, the 101×101 CVRP and VRPTW submatrices and all four directed 111×111 EVRPTW matrices. Return the Chicago PNG as an attachment with the commit, CLE path, instance Parquet path, instance ID and acceptance result. Stop there and wait for the batch instructions.
