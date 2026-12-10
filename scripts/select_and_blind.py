#!/usr/bin/env python3

"""
Psuedo randomly select 24 CCDF_Clean videos and make a blinded copy of them

Design (fixed before any video is examined):
	Eligible pool: MSAD and UCF-Crime only and only the
	7 categories present in BOTH datasets: Assault, Explosion,
	Fighting, RoadAccidents, Robbery, Shooting, Vandalism

	XD-Violence excluded because dataset corruption caused that
	specific dataset to only have the category Explosions.

	12 REAL videos are drawn at random from the eligible REAL pool

	The 12 REAL videos are randomly split into three groups of 4,
	one group per generator (Grok, Sora 2 (generated_openai), VEO)

	For each real video, one generated video is drawn from the
	same dataset and category, from that real video's assigned
	generator. So every category appears equally often among real
	and generated videos (category-matched), and each generator
	contributes exactly 4 videos

	CCDF gives a generated video the same file name as the real
	clip it was made from. A scene (dataset/category/file name)
	is used at most once in the selected 24, so no real clip
	appears with its own generated version, and no two generators'
	versrions of the same scene appear together

	All randomness comes from one seed, written into the key
	so the selection can be reproduced exactly and reported in
	the paper

What it write into the output folder (it never changes CCDF_Clean):
  blind/V01.mp4 ... v24.mp4 byte-for-byte copies under random IDs
  key.csv	blind ID -> source, dataset, category, path, hash,
		label, generator, match group. DO NOT OPEN until
		both families and the verdicts are recorded
  blind_manifest.csv	blind ID and SHA-256 only (safe to view)
  exam_order_pass1.txt	random order for Family B pass 1
  exam_order_pass2.txt	a second, independent order for the rerun
  selection_log.txt	seed, pool sizes, and the rules above(no labels)

Usage:
 python3 select_and_blind.py /path/to/CCDF_Clean /path/to/exam_folder SEED
 SEED is any whole number chosen and report in the paper.
 The same SEED should result in the same exact output.
 It refuses to run if the output folder already has a key.csv
"""
import csv
import hashlib
import random
import shutil
import sys
from pathlib import Path

DATASETS = ("MSAD", "UCF-Crime")
CATEGORIES = ("Assault", "Explosion", "Fighting", "RoadAccidents",
		"Robbery", "Shooting", "Vandalism")
GENERATORS = {"generated_Grok": "Grok", "generated_openai": "Sora 2",
		"generated_VEO": "Veo 3.1"}
VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
N_REAL, PER_GEN = 12, 4

def sha256(path):
	h = hashlib.sha256()
	with open(path, "rb") as f:
		for chunk in iter(lambda: f.read(1 << 20), b""):
			h.update(chunk)
	return h.hexdigest()

def videos(root, source, dataset, category):
	d = root / source / dataset / category
	if not d.is_dir():
		return []
	return sorted(p for p in d.iterdir()
		if p.is_file() and not p.name.startswith(".")
		and p.suffix.lower() in VIDEO_EXT)

def main():
	if len(sys.argv) != 4:
		sys.exit(__doc__)
	root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
	seed = int(sys.argv[3])
	if (out / "key.csv").exists():
		sys.exit(f"{out/'key.csv'} already exists; refusing to overwrite the key.")
	rng = random.Random(seed)

	#1. Eligible real pool in a fixed (sorted) order so the seed reproduces.
	real_pool = [(ds, cat, p) for ds in DATASETS
			for cat in CATEGORIES
			for p in videos(root, "REAL", ds, cat)]
	if len(real_pool) < N_REAL:
		sys.exit(f"Only {len(real_pool)} eligible real videos found; check the path.")

#2-4. Draw reals, assign generators, draw category-matched generated
#videos. A "scene" is dataset/category/file name: CCDF names a generated
#video the same as the real clip it was made from, so each scene may be
#used at most once in the whole set of 24. If a draw cannot satisfy that
#(small categories such as MSAD/Fighting hold only 2 scenes), the whole
#draw is repeated with the same random stream. This is deterministic for a
#given seed, and the number of attempts is logged.

	for attempt in range(1, 1001):
		reals = rng.sample(real_pool, N_REAL)
		gen_slots = [g for g in sorted(GENERATORS) for _ in range(PER_GEN)]
		rng.shuffle(gen_slots)
		used = {(ds, cat, p.stem) for ds, cat, p in reals}
		rows, ok = [], True
		for group, ((ds, cat, rp), gsrc) in enumerate(zip(reals, gen_slots), 1):
			rows.append({"source": "REAL", "dataset": ds, "category": cat,
				"_path": rp, "label": "real", "generator": "none",
				"match_group": group})
			cands = [p for p in videos(root, gsrc, ds, cat)
				if(ds, cat, p.stem) not in used]
			if not cands:
				ok = False
				break
			gp = rng.choice(cands)
			used.add((ds, cat, gp.stem))
			rows.append({"source": gsrc, "dataset": ds, "category": cat,
				"_path": gp, "label": "synthetic",
				"generator": GENERATORS[gsrc], "match_group": group})
		if ok:
			break
	else:
		sys.exit("Could not find a valid draw in 1000 attemps.")

	exts = {r["_path"].suffix.lower() for r in rows}
	if len(exts) > 1:
		print(f"WARNING: extensions differ {sorted(exts)}; an extension that "
			"differs by source would reveal the label.")

	#3. blind IDs in random order, copy bytes only
	rng.shuffle(rows)
	(out / "blind").mkdir(parents=True, exist_ok=True)
	for i, r in enumerate(rows, 1):
		r["blind_id"] = f"V{i:02d}"
		r["original_path"] = str(r["_path"].relative_to(root))
		r["sha256"] = sha256(r["_path"])
		shutil.copyfile(r["_path"], out / "blind" / f"V{i:02d}{r['_path'].suffix.lower()}")

	fields = ["blind_id", "source", "dataset", "category", "original_path",
		"sha256", "label", "generator", "match_group"]
	with open(out / "key.csv", "w", newline="") as f:
		w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
		w.writeheader()
		w.writerows(rows)
	with open(out / "blind_manifest.csv", "w", newline="") as f:
		w = csv.writer(f)
		w .writerow(["blind_id", "sha256"])
		w.writerows([r["blind_id"], r["sha256"]] for r in rows)
	ids = [r["blind_id"] for r in rows]
	for n in (1, 2):
		order = ids[:]
		rng.shuffle(order)
		(out / f"exam_order_pass{n}.txt").write_text("\n".join(order) + "\n")
	(out / "selection_log.txt").write_text(
		f"seed: {seed}\n"
		f"datasets: {', '.join(DATASETS)}\ncategories: {', '.join(CATEGORIES)}\n"
		f"eligible REAL videos: {len(real_pool)}\n"
		f"selected: {N_REAL} real + {PER_GEN} each from {', '.join(GENERATORS.values())}, "
		"each generated video category-matched to one real video\n"
		f"each scene (dataset/category/file name) used at most once\n"
		f"draw attempts needed: {attempt}\n"
		f"total copied: {len(rows)}\n")
	print(f"{len(rows)} videos copied to {out/'blind'}; key written to {out/'key.csv'}.")
	print("Do not open key.csv until both families and the verdicts are recorded.")

if __name__ == "__main__":
	main()	
	
