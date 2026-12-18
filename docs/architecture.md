# Architecture

How data gets from public sources to the site, and how the backtest reuses the same models.

```mermaid
flowchart LR
    subgraph sources[Public sources]
        GH[GitHub<br/>events and GraphQL]
        PYPI[PyPI<br/>releases, descriptions, licences]
        DEPS[deps.dev<br/>dependency trees]
        OSV[OSV<br/>advisories]
        CH[ClickHouse public data<br/>download counts]
    end

    subgraph actions[GitHub Actions, free tier]
        R30[Every 30 minutes<br/>activity refresh]
        WEEK[Weekly<br/>PyPI, downloads, deps.dev, OSV]
    end

    LAKE[(Private lake<br/>Parquet files on Hugging Face)]

    subgraph build[Site build, after each good refresh]
        DBT[DuckDB + dbt<br/>models, 38 data tests,<br/>health score v1]
        NX[NetworkX<br/>criticality, weakest link]
        EMB[fastembed<br/>similar packages]
        EXP[Export<br/>package-level CSVs only]
    end

    SITE[Evidence site on Vercel<br/>scores, search, trends,<br/>check my project, teams]
    DATA[(Public dataset<br/>CC BY 4.0)]

    GH --> R30
    PYPI --> WEEK
    DEPS --> WEEK
    OSV --> WEEK
    CH --> WEEK
    R30 --> LAKE
    WEEK --> LAKE
    LAKE --> DBT
    DBT --> NX
    DBT --> EMB
    DBT --> EXP
    NX --> EXP
    EMB --> EXP
    EXP --> SITE
    EXP --> DATA

    subgraph backtest[Backtest, run by hand]
        HIST[History download<br/>GitHub Actions, resumable]
        SNAP[Lake as of each of 9 past dates<br/>no later data can enter]
        CMP[Compare with baselines<br/>stars, last commit, release, Scorecard]
    end

    GH --> HIST
    HIST --> SNAP
    SNAP -->|same dbt models| DBT
    DBT -.->|scores per date| CMP
```

Key points:

- **The raw lake stays private** because it holds GitHub usernames. Only package-level values leave it.
- **Scores come from one set of dbt models.** The backtest runs those same models on a copy of the lake built as it looked on each past date, so the live score and the tested score cannot drift apart.
- **The site is static.** If a refresh fails, the last good build stays up and the page shows its own age.
- **Search, "check my project" and the team report run in the visitor's browser.** Pasted files are not uploaded. The one optional lookup that sends anything out is the vulnerability check on pinned versions, which asks OSV and only runs when the visitor presses the button.
- **No graph database.** The dependency graph is built in DuckDB and ranked with NetworkX, which is enough at about 2,000 packages.
