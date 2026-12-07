# C5 – computational prototype (SIAAE)

A reproducible Python tool that runs the whole decision procedure defined in C1–C4 for choosing a
**material–manufacturing process** combination for a planetary rover structural component:

```
C3 cost model c(N)  →  hard screening  →  SMARTS / TOPSIS ranking (+ CRITIC control weights)  →  C4 scenarios & robustness
```

> ⚠️ **The shipped data is ILLUSTRATIVE.** The eight variants use typical handbook-style values that have
> **not** been verified. Use the tool to test the method; replace the values (and set `status` to `sourced`)
> before drawing conclusions.

---

## Install (one command)

**macOS / Linux** – needs Python ≥ 3.10 (`brew install python` on macOS):

```bash
curl -fsSL "https://raw.githubusercontent.com/borovas-dev/uni/master/labs/semester%201/Introduction%20to%20the%20studied%20field/Work%20-%20SIAAE/C5%20-%20prototype/bootstrap.sh" | bash
```

**Windows (PowerShell)** – needs Python ≥ 3.10 from python.org (tick *Add python.exe to PATH*):

```powershell
irm "https://raw.githubusercontent.com/borovas-dev/uni/master/labs/semester%201/Introduction%20to%20the%20studied%20field/Work%20-%20SIAAE/C5%20-%20prototype/bootstrap.ps1" | iex
```

This puts the tool in `~/siaae-c5` (Windows: `%USERPROFILE%\siaae-c5`) with its own private `.venv`, so
nothing is installed system-wide. **Running the same command again updates the code and keeps your `data/`.**
Set `C5_HOME` to install somewhere else.

Already have the folder (e.g. a git clone)? Just run `./install.sh` (Windows: `install.bat`) inside it.

## Run

| What | macOS / Linux | Windows |
|---|---|---|
| Graphical interface (browser) | `~/siaae-c5/c5 gui` or double-click `run_gui.command` | double-click `run_gui.bat` |
| Interactive terminal menu | `~/siaae-c5/c5` | `c5.bat` |
| All commands | `c5 --help` | `c5.bat --help` |

If `~/.local/bin` is on your PATH, the installer also creates a global `c5` command.

On Windows, `c5.bat` runs the tool as `.venv\Scripts\python.exe -m siaae_c5`, not through the pip-generated `c5.exe`, because Device Guard / App Control policies on managed (e.g. university) accounts block that unsigned launcher. If `c5.bat` is blocked too, run the same command by hand from the install folder: `.venv\Scripts\python.exe -m siaae_c5 gui`.

### GUI tour
- **Sidebar** – scenario, batch size N, weight set, main method; **Save / Discard / Reset** for the data.
- **📋 Data** – editable tables for variants and C3 cost inputs (add/delete rows, hover headers for units).
- **💶 Cost model** – c(N) breakdown per variant.
- **🚦 Screening** – hard thresholds; failing variants are never ranked.
- **🏆 Ranking** – all four methods side by side, SMARTS contributions, weight settings & fixed bounds.
- **🌪️ Scenarios & robustness** – 130 % budget rule, rank-1 frequency over 64 runs, rank heat-map,
  one-at-a-time weight sensitivity, rank-reversal test, method agreement.
- **⚖️ Pareto** – mass vs cost, non-dominated set.
- **📤 Export** – inputs as Excel (and import back), full report as a .zip.
- **❓ Help** – every formula and a glossary.

### CLI examples
```bash
c5 cost -s stress                       # cost breakdown in the stress scenario
c5 rank -m topsis_vector -w critic      # TOPSIS with CRITIC weights
c5 scenarios                            # budget check, stability, agreement, rank reversal
c5 sensitivity -m smarts_minmax         # how far each weight can move before rank 1 changes
c5 set variants Ti64-LPBF Rm 900        # edit one value (saved to data/)
c5 set cost Al7075-CNC vM 9.5
c5 set config screening.Rm_min 350
c5 report --out results                 # every table (CSV + results.xlsx), report.html, run_info.json
c5 reset-data                           # restore the illustrative sample
```

## Data files (`data/`)
| File | Content |
|---|---|
| `variants.csv` | id, material, process, process_type (CNC/AM), E [GPa], Rm (+lo/hi) [MPa], d [Mg/m³], KIc (+lo/hi) [MPa√m], excluded, status, source |
| `cost_inputs.csv` | C3 parameters per variant (see glossary: `c5 show glossary`) |
| `config.json` | weights, screening thresholds, fixed bounds, scenarios, budget rule, part volume |

Edit them in the GUI, with `c5 set`, in Excel (export → edit → import in the GUI) or by hand.
To share data with the team, send the exported `c5_inputs.xlsx` or the `data/` folder.

## Method → document mapping
| Feature | Source |
|---|---|
| c(N) = cL + cM + cE + cI + cS/N + cP + cQ + cF, rI, cS, cP, cF | C3 §1 |
| Criteria E, Rm, KIc (max), d, price (min) | C2 §1 |
| SMARTS min–max value functions, swing weights 60/60/60/100/15 | C2 §2.1–2.2, §3.1 |
| TOPSIS vector normalisation, Rank Sum weights (d=1, E=Rm=KIc=3, price=5) | C1 §2.2, C2 §2.3, §3.2 |
| CRITIC objective weights | C2 §4 |
| Screening before ranking, exclusion of unsafe variants | C1 §1.1, C4 §3, §6.1 |
| Scenarios optimistic / baseline / moderate / stress, AM lower bound | C4 §5.1 |
| 130 % price-growth rule (AACE Class 3), strict budget | C4 §2 |
| Weight sensitivity, scenario sweeps, normalisation check, rank-1 frequency | C4 §5.2 |
| Rank-reversal-resistant control (SMARTS with fixed bounds) | C4 §3, §6.3 |
| Mass vs cost Pareto front | project brief, C3 §2 |

### Modelling decisions to be aware of
- **E is in GPa** (C2 lists MPa). Normalisation makes the unit irrelevant to the ranking.
- **C3 uses `pI` for both machine power and machine price**; here power is `P_kW` and price `pI`.
- **Price criterion = c(N)** from the cost model; it is always recomputed and never typed in.
- **Part mass** = density × part volume (config `part.volume_cm3`), unless `M_kg` is filled in.
- **Scenario cost change** multiplies the non-material components; **vM change** multiplies the material price.
  This way a scenario never counts the material price twice.
- **130 % rule** compares prices at the *baseline N*, so a batch-size change is not counted as a price increase.
  The full scenario cost at its own N is reported as well.
- **Stress scenario** uses lower-bound Rm/KIc, multiplied by `am_knockdown` (0.9) for AM variants.
- No Monte Carlo simulation is used, in line with the project brief and C4 §1. Uncertainty is handled with scenarios.

## Tests
```bash
.venv/bin/python -m pytest -q
```
Hand-checked control cases: C2 weights (20.3/33.9/5.1 and 33.3/20/6.7), SMARTS values, TOPSIS limit cases,
CRITIC, the C3 cost formula, scenario factors, Pareto, and zero rank reversal for fixed-bounds SMARTS.
