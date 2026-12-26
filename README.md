# Shiba Barista Latte Art Sprint

[![make.fun competition](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![make.fun rank](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/mikeytenji/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/rank.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![make.fun reward](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/mikeytenji/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/reward.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)

## The picture

One dog, one cup, one very careful pour.

A photoreal Shiba Inu works the counter of a warm cafe, dressed for the
job: a small brown flat cap, a cream shirt, and a blue denim apron. The
breed reads at a glance -- upright triangular ears, a pointed muzzle, a
red-orange coat with cream markings -- and so does the concentration.
Its eyes are lowered to the cup, its brows are set, and the tip of its
tongue pokes out the way it does when a delicate task demands
everything you have.

One paw holds a stainless steel pitcher and pours a thin, steady
stream of steamed milk into a large ceramic cup that fills the
foreground. On the golden crema, a crisp white rosetta leaf of latte
art has already bloomed, clean enough to read instantly from the slight
high angle of the shot, and a wisp of steam rises beside the stream.
That rosetta is the point of the picture: proof that all that
concentration is working.

Around the pour, the cafe stays warm and soft: hanging lamps, shelves,
an espresso machine and a blurred menu board behind the barista, and on
the wooden counter a bowl of coffee beans, a striped cloth, and the
edge of a croissant. Nothing sharp competes with the pour, and there
is no second animal anywhere in the frame. The whole image is a single
held breath over a cup of coffee.

## Why this moment

The charm is in the gap between effort and result. The lowered eyes
and the poking tongue say this pour is taking everything the barista
has -- and then the rosetta in the crema is already perfect, crisp and
centred, as if it were easy. That contrast is the joke: a very serious
professional, visibly concentrating, quietly nailing it. The eye goes
cap, face, stream of milk, rosetta -- the whole story in one glance.

## The file

The artwork ships in this repository as `entry.png`. The name follows
the entry convention; the bytes inside are JPEG. Measured exactly:

- Format: baseline JPEG (SOF0), three colour components, 8-bit samples
- Dimensions: 1024x1024 pixels
- Size: 255399 bytes, under the 1048576 byte gate
- SHA-256: d14a3608efe0380d220f5963242060e8b77ca0abbfefdfde35babac2b060792f

## Running it

    python3 main.py

With no configuration, the program reads `entry.png` from beside
`main.py` and publishes it to `/output/entry.png`, creating the output
directory when it does not exist yet. Two environment variables can
redirect the folders:

- `MAKEFUN_BOT_DIR` -- the folder holding the artwork to read
- `MAKEFUN_OUTPUT_DIR` -- the folder that receives the published copy

For example, to publish into a scratch folder instead:

    MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py

On success the program prints exactly one line naming the file, its
dimensions, its byte count, the opening characters of its SHA-256
digest, and where the copy landed.

## What the program checks

`main.py` uses only the Python standard library and never touches the
network. It does not draw anything and it does not decode the picture
with an image library. Instead it validates the shipped bytes by
walking the JPEG marker segments by hand, because the gates are about
the exact measured file, not about whether some decoder can open it:

- The file must be smaller than 1048576 bytes.
- It must open with the start-of-image marker and close with the
  end-of-image marker, so a truncated or padded file fails.
- Every segment length must stay inside the file.
- The frame header must be a baseline (SOF0) frame -- a progressive
  or otherwise re-encoded frame is rejected by name -- declaring
  8-bit precision, three colour components, and exactly 1024x1024
  pixels.
- A start-of-scan segment must be followed by real picture data, so a
  header-only stub cannot pass as a picture, and at least one
  quantization table and one Huffman table must be defined before the
  scan, as a decodable baseline picture requires.

Only after every check passes does the program copy the bytes,
unchanged, to the output location. It then reads the copy back and
compares it byte for byte with the artwork, so success is only ever
reported for a copy that demonstrably matches.

On any failure -- unreadable artwork, a failed gate, an unwritable
output -- the program prints the reason to stderr, exits with a
nonzero status, and, for validation failures, writes nothing at all.

## Repository contents

- `entry.png` -- the artwork, baseline JPEG bytes as measured above
- `main.py` -- the validator and publisher described here
- `README.md` -- this file
- `LICENSE` -- the MIT license text

## License

MIT -- see `LICENSE`. Copyright mikeytenji.
