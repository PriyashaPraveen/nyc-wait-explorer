# Development guide

## Runtime and local setup

Use Python **3.12** for parity with Streamlit Community Cloud's documented default. The latest full local test run used Python 3.14.2; Python 3.12 Cloud deployment has not been run. Dependencies are declared in the repository-root `requirements.txt`.

From the repository root:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app runs on port 8501 by default. Paths are based on `Path(__file__).resolve().parent`, so the entrypoint can be launched from the project root without a machine-specific data path.

The normal local startup uses the bundled cleaned Parquet and both JSON sidecars. It does not require network access, credentials, a database, or a Replit connector. If those assets are absent, `ride_data.prepare()` retains its reproducible TLC download and preparation path; see [Deployment](DEPLOYMENT.md).

## Tests and verification

Run the complete suite:

```sh
python -m unittest discover -s tests -v
```

The latest full run completed with **60 tests passed and 0 failures**. The suite covers cleaning boundaries, airport classification, analytical masks and formulas, data downloads, publishing paths, runtime imports, Streamlit file-watcher behavior, component state, and integrity of the bundled production dataset.

Useful focused checks:

```sh
python -m unittest discover -s tests -p 'test_targeted_analysis.py' -v
python -m unittest discover -s tests -p 'test_runtime_imports.py' -v
python -m unittest discover -s tests -p 'test_artifact_paths.py' -v
python -m unittest discover -s tests -p 'test_streamlit_watching.py' -v
```

The import smoke check runs import groups in fresh subprocesses and blocks network and dataset access. The artifact-path regression test reads the Replit artifact configuration but does not execute build or publish commands. Tests can emit non-failing NumPy/Pandas `Timedelta` deprecation warnings from fixtures.

The clean production simulation used a temporary copy containing app code and only the three processed assets, blocked data downloads, and loaded all six pages. It also exercised 27 native filter states with no Streamlit exceptions. Component state and local HTML behavior are covered by unit/static checks; no browser automation or visual screenshot verification was performed.

## Streamlit configuration and file watching

`.streamlit/config.toml` sets the light application theme, disables usage telemetry, and sets `server.fileWatcherType = "none"`. This matches production behavior and avoids a recursive file watcher. Restart the Streamlit process after changing Python files.

The Replit artifact configuration at `artifacts/nyc-wait-explorer/.replit-artifact/artifact.toml` has separate development and production commands:

- Development launches `../../app.py` from the artifact directory, uses the assigned `$PORT`, enables Streamlit's polling watcher, and excludes generated data and unrelated workspace directories from watching.
- Production launches `app.py` from the repository root, uses the assigned `$PORT`, and disables file watching. Its dependency build targets the artifact's Python 3.11 `.pythonlibs` directory.
- `.replitignore` excludes raw generated data, exports, and Python cache files from that artifact package.
- Root `.replit` declares the older combined Node/Python workspace and runs publishing-path and runtime-import validation workflows. It is not the recommended local or Community Cloud launch command for this Streamlit app.

The root `replit.md` contains stale TypeScript/Postgres scaffolding notes and is not authoritative for this Python application. The Python source, `requirements.txt`, and the artifact configuration above are the relevant implementation references.

## Reproducing the TLC sample

Normal startup should use the versioned cleaned data assets. To rebuild the sample from original TLC data, remove the local processed Parquet and sample metadata, then run:

```sh
rm -f generated-artifacts/uber_jan2025_v1.parquet \
      generated-artifacts/uber_jan2025_v1.json
python ride_data.py
```

If the raw monthly trip file and zone lookup are not already cached locally, this downloads them from the public TLC URLs. The Parquet is approximately 468 MiB; allow several minutes and roughly 1 GB of free disk for the raw file, intermediate work, and processed output. The pipeline uses a seeded uniform sample, writes the cleaned cache and metadata atomically, records the full cleaned-month population, and removes only its raw source downloads after successful preparation. Raw files and temporary artifacts are ignored by Git.

`python ride_data.py` is intentionally a no-op for sample preparation when both the cleaned Parquet and its sample metadata already exist; it only ensures that monthly totals are available. See [Methodology](METHODOLOGY.md) for definitions and formulas.
