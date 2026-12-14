Template for onboarding a new dataset -- not a real dataset itself (`make run`
and the pipeline skip any `datasets/<id>/` folder whose name starts with `_`).

You normally don't create these by hand. Run from the BEM sheet:

```
make run N=3       # the first 3 Seagrass=Y datasets in the sheet
make run ID=570    # or one explicit SEACAR program id
```

The fetch stage fills the identity front matter (program_id, habitat,
description) from SEACAR's program catalog and caches that catalog under
`data/catalog/`, so later runs work offline.

If you do copy this folder manually, set `program_id` in summary.md to your
actual id and rename the folder to match; that's the only required input.
