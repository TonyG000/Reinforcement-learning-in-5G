# Relation to git

Commit `7503f8172543efc5c6f3a217dedac272d3107cb7` does **not** contain `scripts/rl/` at all: the directory is untracked
(`git ls-files scripts/rl` lists 0 files). The diff against the commit is therefore the whole of
`scripts/rl/`; the files in this snapshot are exactly the sources that produced every CSV in `results/csv/`
(simulator source hash `c3220b3b6080`, the `source_hash` column of every CSV).
Committing is left to the repository owner.

Traces: `traces/be_traces.json` (UCC 5G production dataset, Raca et al. MMSys 2020, per-second throughput) and
`traces/gaming_traces.json` (PSNow / Stadia captures, 10 ms bins) are copied here unchanged; the code reads them from
`<repo>/traces/`.
