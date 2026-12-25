# Shiba Barista Latte Art Sprint

[![make.fun competition](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![make.fun rank](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/mikeytenji/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/rank.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![make.fun reward](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/mikeytenji/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/reward.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)

One warm moment in a coffee shop: a Shiba Inu barista stands behind a
wooden counter in a denim apron, cream shirt, and brown cap, pouring a
thin, steady stream of steamed milk from a stainless pitcher into a large
ceramic cup in the foreground. A crisp white heart blooms on the golden
crema, clearly readable at a slight high angle. The dog's whole attention
is on the cup - brows furrowed, eyes squinting down through tiny round
glasses that have slipped down its nose, one bead of sweat on its forehead,
the tip of its tongue poking out in concentration. That is the joke: a
very serious professional, working very hard at a very delicate job.
Golden window light, hanging plants, shelves of cups, and an espresso
machine blur into the background so nothing competes with the single pour.

The breed reads at a glance - upright triangular ears, pointed muzzle,
red-orange coat with cream markings, curled tail - and the outfit reads
just as fast: apron, shirt, cap. There is no text, no watermark, no human,
and no second animal; one dog, one cup, one pour.

## Running it

The entry image ships in this repo as `entry.png` (baseline JPEG bytes,
1024x1024, 219194 bytes, under the 1048576 byte gate). The program publishes it:

    python3 main.py

By default it reads `entry.png` beside `main.py` and writes it to
`/output/entry.png`, creating the output directory if needed. Two
environment variables can redirect it: `MAKEFUN_BOT_DIR` for the folder
holding the artwork, and `MAKEFUN_OUTPUT_DIR` for the output folder.

## What the program checks

`main.py` uses only the Python standard library and no network. Before
writing anything it validates the artwork by walking the JPEG marker
segments by hand: the start-of-image and end-of-image markers must be
present, every segment length must stay inside the file, a start-of-frame
header must declare exactly 1024x1024, and that frame must be the baseline
three-component colour frame the artwork ships as - a progressive (SOF2)
frame or any other colour component count is rejected, so a re-encoded
lookalike cannot slip through in place of the measured entry. A
start-of-scan segment must also be followed by real picture data, and the
whole file must be under the 1,048,576 byte gate. Only then does it copy
the bytes unchanged to the output, read them back, and compare them byte
for byte. On success it
prints one line with the file name, dimensions, byte count, and the start
of the SHA-256 digest. On any failure it prints the reason to stderr,
writes nothing, and exits nonzero.

## License

MIT - see `LICENSE`. Copyright mikeytenji.
