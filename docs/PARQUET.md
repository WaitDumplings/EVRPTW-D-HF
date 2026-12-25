# Three solver views of one delivery instance

An `instance_id` identifies one generated delivery task. All three views share the same day, depot, customer order, demand at each address and split. The objective is to minimize total road distance. There is no hard fleet limit. Each vehicle makes one trip from and back to the same depot. Serve every customer's entire order exactly once. The current generator draws customers from residential inventory within the one-way energy eligibility region.

| Problem | Solver nodes | Node and vehicle settings | Directed road matrices |
|---|---|---|---|
| cvrp | Depot and customers | Demand and load capacity | Shortest distance |
| vrptw | Depot and customers | CVRP settings plus service durations, service start windows and shift | Shortest distance and travel time on the same path |
| evrptw | Depot, customers and selected charging stations | VRPTW settings plus effective charging power, battery and charging rules | Both VRPTW matrices plus distance and time on the fastest path |

For a complete CLE per city and a single solver file per instance, see the [solver output directory](OUTPUT.md). The sharded layout below supports batch publication on Hugging Face.

## Export and read one instance

From the repository root, pass the directory restored in the previous stage. You can also pass a production `.evrp.zip` with `--work "$WORK"`. The command invokes the original restoration tool to verify and unpack the archive.

```bash
python export_instance.py "$OUT/restored" --out "$OUT/hf"
ID=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["instance_id"])' "$OUT/restored/instance.json")
python export_instance.py "$OUT/hf" --instance-id "$ID" --problem cvrp  --out "$OUT/cvrp"
python export_instance.py "$OUT/hf" --instance-id "$ID" --problem vrptw --out "$OUT/vrptw"
```

Each output directory is self-contained. If you choose the problem type at solve time, all three can use the same `hf/` directory. The reader verifies the SHA-256 digests of the nodes and required matrices.

```python
from solver_parquet import load_problem

# hf_dir is the local data directory. Get instance_id from the instances table.
task = load_problem(hf_dir, instance_id, "vrptw")
demand = task.nodes["demand_cm3"].to_numpy()
dist_m = task.matrices["shortest_distance_m"]
time_s = task.matrices["shortest_distance_time_s"]
```

## Hugging Face release layout

A single full EVRPTW Parquet export serves all three solver types. The release has three Dataset Viewer configurations. The default view shows the instance index. Files are partitioned by original split, city and customer count. Each table is sharded independently at roughly 256 MiB of uncompressed Arrow data per shard, then compressed with Zstandard. Preserve the generated README and relative paths when uploading so users can browse or download each table separately. See the [Hub configuration guide](https://huggingface.co/docs/hub/datasets-manual-configuration).

```text
README.md
instances/train/chicago/Cus100/part-00000.parquet
nodes/train/chicago/Cus100/part-00000.parquet
matrix_rows/train/chicago/Cus100/part-00000.parquet
```

| Table | One row represents | Key fields and access |
|---|---|---|
| instances | One delivery task | `instance_id`, city, split, date, depot, customer and station counts, vehicle capacity, method version and problem type. `vehicle_json` holds vehicle rules. Node and matrix digests support validation. |
| nodes | One solver node | Unique key `(instance_id, node_idx)`. Stores stable `location_id`, node type, coordinates and demand in cm³. Times are in seconds since local midnight and power in kW. |
| matrix_rows | One origin and all destinations | Unique key `(instance_id, from_idx)`. Each cost has a `list<float64>` column. Entry j corresponds to `node_idx=j`. The representation preserves fractional precision and both travel directions. |

For example, the shared Chicago Cus100 export contains one index row, 111 node rows and 111 matrix rows. The depot comes first, then customers and finally 10 charging stations. CVRP and VRPTW both use the first 101 nodes and the first 101 rows and columns of each required matrix. VRPTW uses travel time on the shortest-distance path. The full EV view uses the same four matrix keys as `costs.npz`.

The first two tables suffice to browse instances and residential geography. Solvers that need exact road costs can download `matrix_rows` separately. For long-term storage, keep the compact original ZIP and the shared city road assets. They preserve order provenance, station selection and the feasibility witness. In Parquet, `source_protocol_status` reports the witness status of the original EV instance. Local examples without an assigned split retain a null value and appear under `example` in the Viewer.

For a batch, pass several completed instances or use `--input-list` with one input path per line. Each input is unpacked once. Duplicate `instance_id` values raise an error. The destination directory appears only after all inputs finish. For example, run `python export_instance.py --work "$WORK" --input-list completed.txt --out hf-release`.


## Local Chicago Cus100 verification

The six-tract example `chicago-r3-cus100-ring0` was restored and exported to full EV Parquet. CVRP and VRPTW were then exported from that same Parquet dataset. Each export was opened independently and compared with the nodes in the source ZIP and the restored road matrices. All three preserved the same customer IDs, order and per-address demands, totaling 2,796,562.364 cm³. VRPTW and EVRPTW retained identical service durations and windows. The 10 EVRPTW stations and their power ratings matched the original instance.

| View | Nodes | float64 matrix values checked | Byte comparison against the source slice |
|---|---:|---:|---|
| CVRP | 101 | 10,201 | Identical |
| VRPTW | 101 | 20,402 | Identical |
| EVRPTW | 111 | 49,284 | Identical |
