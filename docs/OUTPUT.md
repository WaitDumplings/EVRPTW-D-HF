# Output directory for multiple solvers

The generator stores source data, intermediate files, task ledgers and compressed instances under `WORK`. Use `export_output.py` to create a separate delivery directory. In the example below, Chicago and Dallas each have a complete Stage 1 environment. Each Parquet file under a city represents one Stage 2 instance.

```text
output/
  CLE/
    chicago/
      cle_manifest.json
      public_authority.json
      stage1_validation.json
      roads/  speeds/  customers/  depots/  charging/  ...
      locations.parquet
      location_access_costs.parquet
      shared/                  # Stage 2 roads, locations, inbound and outbound access, and boundaries
    dallas/                    # Created when Dallas is published
  instances/
    chicago/train/Cus100/<instance_id>.parquet
    dallas/val/Cus500/<instance_id>.parquet
```

**A matrix-based solver needs only one instance file.** To display roads, inspect location sources or recompute routes, also copy `CLE/<city>/`. It contains every file listed in the source CLE manifest, the city's acceptance receipt and the matching `shared/` directory. You can copy these files to another machine. Some Stage 1 provenance records retain build-time paths. Solving and cost reconstruction use paths relative to the delivery directory.

## Export a production instance

Run the following commands from the repository root after Stage 1 and `prepare-city`. `OUTPUT` can be on another disk. Each output root uses one version per city. When multiple servers handle the same city, they share the same accepted release CLE.

```bash
OUTPUT=/data/evrptwd-output
python export_output.py --out "$OUTPUT" cle --work "$WORK" --city chicago
F="$WORK/instances/chicago/train/Cus100/instance0001.evrp.zip"
FILE=$(python export_output.py --out "$OUTPUT" instance "$F")
python export_output.py --out "$OUTPUT" plot "$FILE" --dest chicago-cus100.png
```

For an instance already restored with `pipeline.py restore`, replace the final input `"$F"` with its restored directory to reuse all four matrices. The exporter checks the city, residential parameters, CLE manifest and runtime road version. Repeated exports reuse files with identical logical content. Conflicting content at the same path or a different city version raises an error. The export becomes visible atomically upon completion. The publishing filesystem must support POSIX locks and hard links within the filesystem. Solver users can copy the delivered files normally.

## Single-file format

Each row represents a node. Read in ascending `node_idx` order. Node 0 is the depot, nodes 1 through N are customers and the remaining nodes are charging stations. Each of the four cost columns is a `list<float64>`. Entry j gives the cost from the row's origin to node j. The directed matrices are finite and nonnegative with a zero diagonal. Every list has as many entries as there are nodes. The original ZIP retains the sampling records, source orders and route witness.

| Column | Units and meaning |
|---|---|
| shortest_distance_m | Length of the shortest path in meters, used as the primary objective |
| shortest_distance_time_s | Travel time in seconds on that same shortest path, used by default |
| fastest_time_distance_m | Length in meters of the fastest path |
| fastest_time_s | Travel time in seconds on that same fastest path |

The Parquet metadata key `evrptwd.instance` stores UTF-8 JSON. Generation servers write `evrptwd_solver_instance_v1`. The Hugging Face release uses `evrptwd_solver_instance_v2` with uniform fields for the solver inputs. One reader handles both. `payload.instance` records `instance_id`, vehicle JSON, day type, node count and matrix hashes. `payload.cle` identifies the city and the SHA-256 digests for the source CLE manifest, shared assets and calibration. `payload.rules` defines units and solver semantics. The content digest covers this information and the logical node and matrix digests. Each matrix is hashed as row-major little-endian float64, so Parquet compression and physical row order can change.

CVRP uses the distance submatrix for the depot and customers. VRPTW adds travel times along those same paths, service durations, hard service start windows and the shift. EVRPTW adds charging stations. Energy use equals distance in km times the vehicle's kWh/km coefficient. Vehicles must meet the minimum SOC on arrival at every node, including the depot. Stations charge linearly to full at their effective power in kW and allow repeat visits. Routes start and end at the depot. Time is in seconds since local midnight. Waiting is allowed. Each solver reports total meters using the original float64 distances, including the directed arcs leaving and returning to the depot. Integer-only solvers record scaling and rounding choices and recompute the final distance on the original matrices.

## Load an instance in a solver

After copying a CLE and an instance to another machine, run `python export_output.py --out "$OUTPUT" verify-cle --city chicago --instance "$FILE"` on the receiving machine to check file integrity and confirm the referenced city version.

```python
from instance_file import read_instance

task = read_instance("my-chicago-instance.parquet", "vrptw")
D = task.matrices["shortest_distance_m"]
T = task.matrices["shortest_distance_time_s"]
# A route is [0, customer index, ..., 0]. Sum the original float64 arc lengths.
distance_m = sum(D[i, j] for i, j in zip(route, route[1:]))
```

The Python solver environment needs only `instance_file.py`, `solver_parquet.py`, NumPy and PyArrow. You may distribute both reader modules with the solver.

For a solver without Arrow, convert the files once on a machine with Python and copy only the converted directory.

```bash
python export_output.py unpack "$FILE" --problem evrptw --dest "$OUT/for-cpp"
```

Read `nodes.tsv`, `vehicle.json` and `instance.json`. The metadata retains the CLE version binding, the source instance's logical digest and SHA-256 digests of the bytes of the first two files. The recipient can check them with standard SHA-256 tools. The `matrices` section of `instance.json` lists the name, shape and digest of every `.f64le` file. In a matrix with n columns, element (i,j) starts at byte offset `8*(i*n+j)`. Read it as an IEEE 754 little-endian double. The `--problem cvrp|vrptw|evrptw` option selects the nodes, operating rules, vehicle data and matrices for the view. All views retain the original `instance_id`.

To collect release files, enumerate published city names and match `instances/*/*/Cus*/*.parquet`. Interrupted writes use hidden temporary files ending in `.partial`. Temporary city directories begin with a dot. `quota_release.py project` and `merge` create the initial Hugging Face release with one shared file per instance for all three problems. See [assembly and merging](CITY_DELIVERY.md). Solvers that require three tables can use `export_instance.py` for a separate export. See the [three-table format](PARQUET.md).
