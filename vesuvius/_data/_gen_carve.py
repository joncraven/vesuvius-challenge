#!/usr/bin/env python3
"""Generate vesuvius/_data/p4_reserved_carve.json + the cross-reference table.

Sources (all fetched 2026-12-18, cited in the doc):
- 13 GP volume ids + reserved-z wording: live scrollprize.org/prizes
- z-extent per volume: S3 level-0 zarr 0/.zarray shape[0] (fsspec range-read, no bulk)
- carve convention [floor(2*Z/3), Z): ATLAS-15k README (rev fabd0c5), cross-checked
  by its per-scroll reserved-patch table (only these 13 have >0 reserved patches)
"""
import json
from pathlib import Path

# --- 13 GP volumes: (scroll, scan_id, um, kev, level0 Z from S3 0/.zarray) ---
GP = [
    ("PHerc0125", "20250821151825", 9.362, 113, 20840),
    ("PHerc0191", "20250821151635", 9.362, 113, 18977),
    ("PHerc0211", "20250821151803", 9.362, 113, 19416),
    ("PHerc0257", "20250821151750", 9.362, 113, 18872),
    ("PHerc0268", "20251110183117", 8.640, 116, 14833),
    ("PHerc0358", "20250821151737", 9.362, 113, 14744),
    ("PHerc0800", "20250521135224", 8.640, 116, 24298),
    ("PHerc0813", "20250821151723", 9.362, 113, 16993),
    ("PHerc0826", "20250821151701", 9.362, 113, 16920),
    ("PHerc1203", "20250820131727", 9.362, 113, 18977),
    ("PHerc1218", "20250521120456", 8.640, 116, 23247),
    ("PHerc1447", "20250521151220", 8.640, 116, 24297),
    ("PHerc1545", "20250821151648", 9.362, 113, 20961),
]

S3 = "https://vesuvius-challenge-open-data.s3.amazonaws.com"
PRIZES = "https://scrollprize.org/prizes"
ATLAS = "https://huggingface.co/datasets/Qualzz20/ATLAS-15k (rev fabd0c5)"

volumes = []
for scroll, scan_id, um, kev, Z in GP:
    threshold = (2 * Z) // 3  # floor(2*Z/3); exact integer, no float error
    z_max = Z - 1
    scan_dir = f"{scan_id}-{um:.3f}um-1.2m-{kev}keV-masked"
    zarr_url = f"{S3}/{scroll}/volumes/{scan_dir}.zarr"
    volumes.append({
        "scroll": scroll,
        "volume_id": scan_id,
        "scan": scan_dir,
        "scan_url": zarr_url,
        "voxel_um": um,
        "kev": kev,
        "z_min": 0,
        "z_max": z_max,
        "z_total_slices": Z,
        "carve_z_threshold": threshold,
        "carve_interval_half_open": [threshold, Z],
        "carve_fraction": round(threshold / Z, 6),
        "carve_note": "reserved = voxel-index range [carve_z_threshold, z_total_slices); floor(2*Z/3) exact",
    })

# cross-reference: our candidate training sources
cross = {
    "aligned_21_corpus": {
        "file": "src/vesuvius/ink_detection/configs/aligned21_fixed_scroll_prior.json",
        "scrolls": ["0139", "0814", "1667", "Paris4"],
        "verdict": "ALL NON-GP. None of 0139/0814/1667/Paris4 is among the 13 GP volume ids "
                   "(0 reserved patches each in ATLAS-15k; 0 mentions in live scrollprize GP list). "
                   "No carve applies; no reserved-third overlap possible.",
        "reserved_overlap": "none",
    },
    "expanded9_c4_c5": {
        "file": "vesuvius/c4_corpus.py",
        "train_objects": ["pherc0139-w016", "pherc0139-w017", "pherc0139-w028", "pherc0139-w039",
                          "fragment1-exposed", "fragment2-exposed", "phercparis4-w00", "pherc0814-46527"],
        "heldout_objects": ["fragment3-exposed", "fragment4-exposed", "fragment5-exposed",
                            "pherc1667-w028", "fragment6-exposed"],
        "verdict": "ALL NON-GP (0139/0814/1667/Paris4/Paris1/0051 fragments). PHerc0139 objects are "
                   "NOT in the reserved third because PHerc0139 is not a GP volume. C4/C5 safe as-is.",
        "reserved_overlap": "none",
    },
    "night_hunt": {
        "pherc0826": {
            "is_gp": True,
            "note": "PHerc0826 IS a 2027 GP volume (227/618 ATLAS-15k patches reserved). "
                    "Used by p0-c3 (seed x,y,z=2944,7680,160) and the 2026-12-18 nightly "
                    "(seed 5072,4208,1008). Both seed z-coords (160, 1008) are BELOW carve@11280, "
                    "so the documented seeds are outside the reserved third; BUT any 0826 training "
                    "window must be rejected if its z range intersects [11280, 16920).",
        },
        "pherc0483B": {
            "is_gp": False,
            "note": "PHerc0483B (20251124083638, 8.64um) is NOT a GP volume (0 reserved patches in "
                    "ATLAS-15k). Nightly rescan on 0483B is safe; no carve applies.",
        },
    },
    "fl2_fallback": {
        "pherc0268": {
            "is_gp": True,
            "note": "PHerc0268 IS a 2027 GP volume (19/22 ATLAS-15k patches reserved). "
                    "FL2 fallback target; if ever used for training, carve z in [9888, 14833).",
        },
    },
}

doc = {
    "schema_version": 1,
    "generated": "2026-12-18",
    "prize": "3D Ink Detection Prize (2027 Grand Prize lane)",
    "prize_amount_usd": 150000,
    "deadline": "2027-01-10T23:59:00-08:00",
    "reserved_rule": (
        "Reserved evaluation regions are the highest-z third of each 8-9 um scroll volume listed "
        "under the 2027 Grand Prize (the highest 1/3 of that listed volume's z-voxel range), plus "
        "any other scan, at any resolution, covering the same physical region. No data from them "
        "may be used for training in any form. (verbatim, scrollprize.org/prizes)"
    ),
    "carve_convention": {
        "formula": "carve_z_threshold = floor(2 * Z / 3); reserved = [carve_z_threshold, Z) "
                   "half-open on voxel index (z axis)",
        "source": "ATLAS-15k README rev fabd0c5: 'For the 13 prize reference scans, the reserved "
                  "interval is [floor(2 * Z / 3), Z), where Z is the number of slices at level 0.'",
        "cross_check": "ATLAS-15k per-scroll reserved-patch table: exactly these 13 volumes have "
                       "3DINK_PRIZE_ALLOWED=false (1,810 patches reserved); all others 0. Independent "
                       "confirmation of the GP volume list.",
        "axis_orientation": "Level-0 zarr .zattrs multiscales axes = [z, y, x]; z is axis 0 = "
                            "shape[0]. 'Highest-z third' = highest voxel index (the end the scanner "
                            "swept last). z_start/z_end in metadata.json are physical table coords "
                            "(e.g. 0826 z_start=-338.3mm, z_end=-189.47mm, z_step=9.302um) and do "
                            "NOT flip the voxel-index convention. Ambiguity is immaterial to the "
                            "carve: the reserved region is the high-index end regardless of which "
                            "physical end is 'top'.",
    },
    "sources": {
        "gp_volume_list_and_rule": PRIZES,
        "z_extent_per_volume": f"{S3}/<scroll>/volumes/<scan>.zarr/0/.zarray (S3 level-0 zarr, "
                               "range-read, no bulk download; G6-compliant)",
        "carve_convention": ATLAS,
    },
    "volumes": volumes,
    "cross_reference": cross,
    "trainer_contract": {
        "reject_rule": "A training window for any scroll S is FORBIDDEN if S's scan maps to one of "
                       "these 13 GP volume ids (same physical region at any resolution) AND the "
                       "window's z range [z_lo, z_hi] intersects [carve_z_threshold, z_total_slices).",
        "how_to_enforce": "For each candidate window: (1) resolve the scroll to a GP volume id via "
                          "the scan name (voxel_um + kev) or physical region; (2) if GP, look up "
                          "carve_z_threshold; (3) reject if z_hi >= carve_z_threshold "
                          "(half-open). Equivalently clip z_hi = min(z_hi, carve_z_threshold - 1).",
        "note": "Same physical region at OTHER resolutions (2.4um, 8um level-1/2, surface models) "
                "carve at the equivalent fraction of THAT scan's z range (highest third).",
    },
}

out_dir = Path("vesuvius/_data")
out_dir.mkdir(parents=True, exist_ok=True)
out_path = out_dir / "p4_reserved_carve.json"
out_path.write_text(json.dumps(doc, indent=2) + "\n")

# print summary table
print(f"wrote {out_path} ({out_path.stat().st_size} bytes)")
print()
print(f"{'scroll':10s} {'scan':20s} {'um':>6s} {'Z':>7s} {'carve@':>7s} {'frac':>6s}")
for v in volumes:
    print(f"{v['scroll']:10s} {v['volume_id']:20s} {v['voxel_um']:6.3f} "
          f"{v['z_total_slices']:7d} {v['carve_z_threshold']:7d} {v['carve_fraction']:6.3f}")
print()
print("cross-ref summary:")
for k, v in cross.items():
    if isinstance(v, dict) and "verdict" in v:
        print(f"  {k}: {v['verdict'][:120]}...")
    elif isinstance(v, dict):
        for sub, info in v.items():
            print(f"  {k}.{sub}: is_gp={info.get('is_gp', '?')}")
