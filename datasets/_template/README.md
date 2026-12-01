Template for onboarding a new dataset -- not a real dataset itself (`make all` and
the pipeline skip any `datasets/<id>/` folder whose name starts with `_`).

You normally don't copy this by hand. Use the catalog instead:

```
make programs                  # browse SEACAR programs (seagrass-only; ALL=1 for all)
make add DATASETS="570 3014"   # create datasets/<id>/summary.md for the chosen ids
```

`make add` fills the identity front matter (program_id, habitat, description)
from SEACAR's own program list and caches that catalog under `data/catalog/`,
so it works offline afterwards. `make dataset DATASET_ID=...` will also
scaffold a missing summary.md by itself -- `add` just lets you choose up front.

If you do copy this folder manually, set `program_id` in summary.md to your
actual id and rename the folder to match; that's the only required input.
