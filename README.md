# EVRPTW-D

EVRPTW-D generates electric van delivery tasks from public data in 11 U.S. cities. The [release plan](docs/METHOD.md) covers 17,400 instances. Each instance supports CVRP, VRPTW and EVRPTW on the same customer locations and directed road network. The repository includes a Python pipeline, fitted parameters, source manifests and tests. Each server downloads data from the providers, clips it to the assigned cities and builds the models locally. Stage 1 estimates residential unit counts and fills missing power ratings for compatible chargers separately in each city. City receipts use `evrptwd_local_city_v1`. Stage 2 uses `2026-11-18-r3`.

## Installation

Use Python 3.11, a filesystem that supports POSIX file locks and the `osmium` command-line tool. Install the CLI with `apt-get install osmium-tool` on Debian or Ubuntu, or `brew install osmium-tool` on macOS. The separate Python package `osmium` reads PBF files. Run the following commands from the root of the cloned repository.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
osmium --version
python pipeline.py --help
```

## Generate the first Chicago instance in a new working directory

```bash
WORK=/data/evrptwd
CITY=chicago
python pipeline.py --work "$WORK" sources --city "$CITY" --workers 2
python pipeline.py --work "$WORK" stage1 --city "$CITY" --workers 2
python pipeline.py --work "$WORK" prepare-city --city "$CITY"
python pipeline.py --work "$WORK" plan --city "$CITY"
python pipeline.py --work "$WORK" stage2 --city "$CITY" --split train --n 100 --limit 1
```

This example prepares geographic inputs for Chicago and the shared public order catalog. Stage 1 computes nearest neighbors, quality thresholds and power estimates for comparable charging ports from Chicago data. To resume an interrupted run, repeat the same commands in the same working directory with the same version.

By default, `sources` downloads the dated Geofabrik PBF for `2026-11-01`. Pass `--osm-date YYYY-MM-DD` to select a different snapshot. The source lock records that choice so other machines can reuse it. The public AFDC API defaults to `DEMO_KEY`. For production, set `AFDC_API_KEY` to your own free key. See [data sources and terms](docs/SOURCES.md) for the files and usage conditions.

## Generate all 11 cities on four servers

Each server builds a City Logistics Environment (CLE) and instances for its assigned cities. The [batch plan](docs/BATCH.md) covers 17,400 preregistered slots. After each city export, the batch script runs `quota_release.py fill`. It reuses successful replacements and redraws slots with insufficient candidate capacity until every group meets its quota. Each server first sends three small manifests per city. The merge server checks all 17,400 instances with `merge --check-only`. See [city quotas, manifest packaging and release assembly](docs/CITY_DELIVERY.md).

## Plot and restore an instance

```bash
F="$WORK/instances/chicago/train/Cus100/instance0001.evrp.zip"
python pipeline.py --work "$WORK" plot "$F" --out chicago-instance1.png
python pipeline.py --work "$WORK" restore "$F" --out "$WORK/restored/chicago-instance1"
```

Each archive includes `nodes.txt`, ordered by depot, customers and charging stations (CS). Each row records the location ID, coordinates, demand, service time, time window and effective charging power. `vehicle.json` holds vehicle parameters. `orders.json` and related files record orders by address, station selection and a route that demonstrates feasibility. The restore command uses the city's `shared/chicago/` directory to rebuild and verify the hashes of four directed matrices in `costs.npz`. One pair gives distance and travel time along the shortest path. The other gives both quantities along the fastest path. Instances without a feasibility witness go to `uncertified/`. The original task ledger records generation failures. Generation places no limit on the fleet size used for the witness.

## Use the instances with other solvers

Run `export_output.py` to put the CLE for each accepted city in `output/CLE/<city>/` and each instance in `output/instances/<city>/<split>/Cus<N>/<instance_id>.parquet`. Matrix-based solvers need only the Parquet file. Solvers that use the underlying road graph also need the city's CLE. The standalone file supports CVRP, VRPTW and EVRPTW. A binary export lets C++ solvers read the same data without Arrow. See the [output layout, formats and commands](docs/OUTPUT.md).

## Export CVRP, VRPTW and EVRPTW views

Export a restored instance as a browsable Parquet dataset. All three problem variants share the same `instance_id`, customer order and demands. The default export contains the full EVRPTW data. Select CVRP or VRPTW at read time or export either separately.

```bash
python export_instance.py "$WORK/restored/chicago-instance1" --out "$WORK/parquet/chicago-instance1"
```

See the [Parquet format](docs/PARQUET.md) for solver commands, the three tables, matrix ordering and the shard layout by split and city.

## Run the tests

Run `python -m pytest -q`. If the full Amazon order catalog is available locally, run `EVRPTWD_TEST_CATALOG="$WORK/public/amazon" python -m pytest -q` to include two-process generation, restoration and retry tests.

To publish accepted cities on Hugging Face, run `quota_release.py project` on each server. The merge server runs `merge --accepted-shards` to assemble the public directory and check it against the original index. Each instance includes a consistent set of nodes, vehicle parameters and road matrices. See [shard commands and release layout](docs/CITY_DELIVERY.md#4-export-accepted-cities-as-hugging-face-shards).
