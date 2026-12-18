---
license: mit
pretty_name: ATLAS 15k
size_categories:
- 10K<n<100K
tags:
- vesuvius-challenge
- herculaneum
- papyrus
- x-ray-ct
- 3d
- surface
dataset_info:
  features:
  - name: id
    dtype: string
  - name: scroll
    dtype: string
  - name: scan
    dtype: string
  - name: voxel_um
    dtype: float32
  - name: size_vx
    list: int32
    length: 2
  - name: centre_xyz
    list: int32
    length: 3
  - name: box_min_xyz
    list: int32
    length: 3
  - name: box_max_xyz
    list: int32
    length: 3
  - name: area_cm2
    dtype: float32
  - name: x
    list:
      list: float32
  - name: y
    list:
      list: float32
  - name: z
    list:
      list: float32
  - name: 3DINK_PRIZE_ALLOWED
    dtype: bool
  splits:
  - name: train
    num_bytes: 8621597636
    num_examples: 14678
  download_size: 8608185206
  dataset_size: 8621597636
configs:
- config_name: default
  data_files:
  - split: train
    path: data/train-*
---

# ATLAS 15k

14,678 recto surface patches traced in the X-ray CT scans of 28 Herculaneum scrolls from the
[Vesuvius Challenge open data](https://scrollprize.org/data), for a total of 2,306 cm² of papyrus.

The recto is the writing side of a papyrus sheet. Each patch gives the position of that surface, inside the
original scan, on a regular grid of nodes. You can use it to read the scroll's surface (flattening, ink detection),
or to train and evaluate 3D surface detection models.

## Content

One row per surface patch:

| column | type | description |
|---|---|---|
| `id` | string | `<scroll>-x<cx>-y<cy>-z<cz>`, from the patch centre in voxels |
| `scroll` | string | scroll name, e.g. `PHerc0800` |
| `scan` | string | URL of the full resolution (level 0) OME-Zarr array of the CT scan the coordinates refer to |
| `voxel_um` | float | voxel size of that scan, in µm |
| `size_vx` | [int, int] | patch size in voxels along the grid (columns, rows) |
| `centre_xyz` | [int, int, int] | patch centre in the scan, voxels |
| `box_min_xyz`, `box_max_xyz` | [int, int, int] | bounding box of the patch in the scan, voxels |
| `area_cm2` | float | surface area of the patch |
| `x`, `y`, `z` | float32 grid (rows × columns) | position of each node in the scan, in voxels; neighbouring nodes are 2 voxels apart on the surface; `-1` where the patch has no node |
| `3DINK_PRIZE_ALLOWED` | bool | Whether the entire surface patch is outside the reserved evaluation region for the 3D Ink Detection Prize |

The flag uses the full patch Z extent in its reference scan, including patches crossing the cutoff. It is false for 1,810 patches and true for 12,868. For the 13 prize reference scans, the reserved interval is `[floor(2 * Z / 3), Z)`, where `Z` is the number of slices at level 0. The flag covers the surface geometry. CT crops or other data read around a patch must be checked separately. For other resolutions of the same scroll, use the same physical evaluation region. [Vesuvius Challenge rules](https://scrollprize.org/prizes#3d-ink-detection-prize)

The CT scans are not part of this dataset: `scan` points to the public Vesuvius Challenge volume, an 8-bit array
indexed `[z, y, x]`, read directly from its URL as below.

## Usage

```python
import numpy as np
import zarr                      # zarr 2.x with fsspec and aiohttp, for https stores
from datasets import load_dataset

surfaces = load_dataset("Qualzz20/ATLAS-15k", split="train", streaming=True)
surface = next(iter(surfaces))

x, y, z = (np.asarray(surface[a], np.float32) for a in "xyz")
valid = x >= 0
nodes = np.stack([x[valid], y[valid], z[valid]], 1)
low, high = np.floor(nodes.min(0)).astype(int), np.ceil(nodes.max(0)).astype(int) + 1

volume = zarr.open(surface["scan"], mode="r")
crop = volume[low[2]:high[2], low[1]:high[1], low[0]:high[0]]
ix, iy, iz = (np.rint(nodes[:, k]).astype(int) - low[k] for k in range(3))
image = np.zeros(x.shape, np.uint8)
image[valid] = crop[iz, iy, ix]  # the CT on the surface, 1 pixel per node
```

## Scrolls

| scroll | scan | voxel (µm) | patches | area (cm²) | 3D Ink reserved patches |
|---|---|---|---|---|---|
| PHerc0009B | 20250521125136-8.640um-1.2m-116keV-masked | 8.64 | 189 | 27.4 | 0 |
| PHerc0125 | 20250821151825-9.362um-1.2m-113keV-masked | 9.362 | 1,038 | 173.7 | 299 |
| PHerc0139 | 20250728140407-9.362um-1.2m-113keV-masked | 9.362 | 1,178 | 200.1 | 0 |
| PHerc0175A | 20250521115057-8.640um-1.2m-116keV-masked | 8.64 | 1,323 | 192.3 | 0 |
| PHerc0175B | 20250521125822-8.640um-1.2m-116keV-masked | 8.64 | 101 | 13.9 | 0 |
| PHerc0191 | 20250821151635-9.362um-1.2m-113keV-masked | 9.362 | 68 | 11.0 | 34 |
| PHerc0211 | 20250821151803-9.362um-1.2m-113keV-masked | 9.362 | 103 | 17.3 | 2 |
| PHerc0257 | 20250821151750-9.362um-1.2m-113keV-masked | 9.362 | 44 | 7.1 | 17 |
| PHerc0268 | 20251110183117-8.640um-1.2m-116keV-masked | 8.64 | 22 | 3.1 | 19 |
| PHerc0306B | 20250521133212-8.640um-1.2m-116keV-masked | 8.64 | 1,131 | 163.5 | 0 |
| PHerc0343 | 20250521140437-8.640um-1.2m-116keV-masked | 8.64 | 67 | 9.6 | 0 |
| PHerc0358 | 20250821151737-9.362um-1.2m-113keV-masked | 9.362 | 86 | 14.1 | 13 |
| PHerc0483A | 20250521140913-8.640um-1.2m-116keV-masked | 8.64 | 75 | 10.6 | 0 |
| PHerc0483B | 20251124083638-8.640um-1.2m-116keV-masked | 8.64 | 27 | 3.7 | 0 |
| PHerc0490A | 20250521151210-8.640um-1.2m-116keV-masked | 8.64 | 9 | 1.3 | 0 |
| PHerc0490B | 20250521151215-8.640um-1.2m-116keV-masked | 8.64 | 38 | 5.2 | 0 |
| PHerc0800 | 20250521135224-8.640um-1.2m-116keV-masked | 8.64 | 2,022 | 311.2 | 199 |
| PHerc0813 | 20250821151723-9.362um-1.2m-113keV-masked | 9.362 | 580 | 96.0 | 212 |
| PHerc0814 | 20250804134230-9.362um-1.2m-113keV-masked | 9.362 | 614 | 102.1 | 0 |
| PHerc0826 | 20250821151701-9.362um-1.2m-113keV-masked | 9.362 | 618 | 103.2 | 227 |
| PHerc0841 | 20250821151531-9.366um-1.2m-113keV-masked | 9.366 | 541 | 89.0 | 0 |
| PHerc0846A | 20250728152254-9.362um-1.2m-113keV-masked | 9.362 | 581 | 95.5 | 0 |
| PHerc0846B | 20250804142305-9.362um-1.2m-113keV-masked | 9.362 | 504 | 83.4 | 0 |
| PHerc1203 | 20250820131727-9.362um-1.2m-113keV-masked | 9.362 | 812 | 135.1 | 279 |
| PHerc1218 | 20250521120456-8.640um-1.2m-116keV-masked | 8.64 | 739 | 104.8 | 121 |
| PHerc1447 | 20250521151220-8.640um-1.2m-116keV-masked | 8.64 | 1,477 | 218.3 | 195 |
| PHerc1451 | 20250521151225-8.640um-1.2m-116keV-masked | 8.64 | 6 | 1.4 | 0 |
| PHerc1545 | 20250821151648-9.362um-1.2m-113keV-masked | 9.362 | 685 | 112.0 | 193 |
| **total** | | | **14,678** | **2,305.7** | **1,810** |

## License

[MIT](https://opensource.org/license/mit). The CT scans themselves are Vesuvius Challenge
open data and follow its own terms.
