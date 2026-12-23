# He's Doing the Dishes (Turkey Leg in the Apron Pocket)

[![bounty](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)
[![rank](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/fynix39/guilty-dog-doing-dishes/rank.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)
[![reward](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/fynix39/guilty-dog-doing-dishes/reward.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)

Entry for the make.fun contest **Caught Red-Pawed: The Guilty Dog Christmas
Picture Contest**.

The dog has a plan: if he is caught doing the dishes, nobody will ask about
the Christmas dinner. He stands on a step-stool at a sink piled with foam,
apron on, sponge in paw, wearing his stiffest innocent grin and a hard
side-eye. Behind him the dinner table tells the truth — a picked-clean turkey
carcass, tilted plates, gravy running off the cloth, a leaning candle. And
the cover-up has one flaw: a whole turkey leg is sticking out of his apron
pocket, bone and all. There is gravy on his chin.

## How it works

`main.py` is pure Python standard library (`math`, `os`, `struct`, `zlib` —
no Pillow). It carries its own rasterizer — scanline ellipses (including
rotated), polygons, thick paths and arcs on a 2x supersampled canvas, box
downsampled for anti-aliasing — and its own PNG encoder. Running it writes a
deterministic 1024x1024 `entry.png` (about 57 KB) into `MAKEFUN_OUTPUT_DIR`
when set, otherwise the current directory, with mode 0644. Two runs are
byte-identical; runtime is about 1.6 seconds.

```sh
python3 main.py            # writes ./entry.png
MAKEFUN_OUTPUT_DIR=/output python3 main.py
```

`entry.png` in this repository is the rendered picture.

## License

MIT — see [LICENSE](LICENSE).
