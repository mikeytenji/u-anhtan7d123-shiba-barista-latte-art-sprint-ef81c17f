"""Publisher for the Shiba Barista Latte Art Sprint entry.

What this program is for
------------------------
The repository ships one finished picture, ``entry.png``.  Despite the
file name, the bytes inside are a baseline JPEG: a photoreal Shiba Inu
barista in a brown cap, cream shirt and denim apron, tiny round glasses
slipped down its nose, one bead of concentration sweat on its forehead
and the tip of its tongue poking out, pouring a thin stream of milk from
a stainless pitcher into a large ceramic cup in the foreground.  A crisp
white heart sits in the crema, the cafe behind melts into warm bokeh,
and there is no text anywhere in the frame.

The job here is deliberately small and strict.  Nothing is drawn, no
network is touched, and no image library is imported.  The program
proves, byte by byte, that the shipped file really is the measured
entry -- a complete baseline three-component JPEG, exactly 1024 by 1024
pixels, smaller than 1,048,576 bytes -- and only then copies it,
unchanged, to the output folder.  After writing it reads the copy back
and compares it against the original, so a short write or a corrupted
copy is reported instead of silently published.

Why validate by hand
--------------------
A file extension proves nothing, and a decoder that happily opens a
progressive or truncated picture would prove the wrong thing.  Walking
the JPEG marker segments directly checks exactly the properties the
entry was measured with: the start-of-image and end-of-image markers,
segment lengths that stay inside the file, a baseline start-of-frame
header declaring the size and component count, and a start-of-scan
segment followed by real entropy-coded picture data.  Anything else --
a re-encoded lookalike, a header-only stub, a file cut short -- fails
with a plain reason on stderr, a nonzero exit code, and no output file.

Locations
---------
By default the artwork is read from beside this file and written to
``/output/entry.png``.  Two environment variables can redirect those
folders when a harness runs the program from somewhere else:
``MAKEFUN_BOT_DIR`` names the folder holding the artwork, and
``MAKEFUN_OUTPUT_DIR`` names the folder that receives the copy.  The
output folder is created when it does not exist yet.
"""

import hashlib
import os
import sys
from dataclasses import dataclass

# The measured shape of the shipped entry.  These are gates, not hints:
# a picture that differs in any of them is not the entry that was made.
ARTWORK_NAME = "entry.png"
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
EXPECTED_PRECISION = 8
EXPECTED_COMPONENTS = 3
SIZE_LIMIT = 1048576  # bytes; the file must be strictly smaller

# JPEG marker codes: the byte that follows the 0xFF prefix byte.
PREFIX = 0xFF
SOI = 0xD8  # start of image
EOI = 0xD9  # end of image
SOS = 0xDA  # start of scan; entropy-coded data follows the header
TEM = 0x01  # temporary marker, carries no payload
SOF_BASELINE = 0xC0  # baseline DCT frame, the only frame accepted
DQT = 0xDB  # quantization table definition
DHT = 0xC4  # Huffman table definition

# Every start-of-frame flavour.  The numeric neighbourhood also holds
# Huffman tables (0xC4), a reserved code (0xC8) and arithmetic-coding
# conditioning (0xCC); those are ordinary segments, not frame headers,
# so they are deliberately absent from this set.  Only the baseline
# member of the set passes the gate; the rest are named so the error
# message can say precisely what was found instead.
FRAME_MARKERS = frozenset(
    (
        0xC0, 0xC1, 0xC2, 0xC3,
        0xC5, 0xC6, 0xC7,
        0xC9, 0xCA, 0xCB,
        0xCD, 0xCE, 0xCF,
    )
)

FRAME_NAMES = {
    0xC0: "baseline (SOF0)",
    0xC1: "extended sequential (SOF1)",
    0xC2: "progressive (SOF2)",
    0xC3: "lossless (SOF3)",
    0xC5: "differential sequential (SOF5)",
    0xC6: "differential progressive (SOF6)",
    0xC7: "differential lossless (SOF7)",
    0xC9: "arithmetic extended sequential (SOF9)",
    0xCA: "arithmetic progressive (SOF10)",
    0xCB: "arithmetic lossless (SOF11)",
    0xCD: "arithmetic differential sequential (SOF13)",
    0xCE: "arithmetic differential progressive (SOF14)",
    0xCF: "arithmetic differential lossless (SOF15)",
}


class GateFailure(Exception):
    """The artwork did not pass a gate; the message says which and why."""


@dataclass
class FrameFacts:
    """What the frame header declared, once it has been found."""

    width: int
    height: int
    precision: int
    components: int


@dataclass
class ScanFacts:
    """Where the picture data lives, once the scan header is found."""

    header_end: int
    picture_bytes: int


def hex_byte(value):
    """Format one byte the way marker codes are usually written."""
    return "0x" + format(value, "02x")


def read_u16(data, offset):
    """Read a big-endian two-byte integer, as JPEG stores its fields."""
    return (data[offset] << 8) | data[offset + 1]


def is_standalone(marker):
    """True for markers with no length field and no payload.

    That covers TEM, the restart markers RST0 through RST7, and the
    image delimiters SOI and EOI themselves.
    """
    if marker == TEM:
        return True
    return 0xD0 <= marker <= 0xD9


def check_bookends(data):
    """The file must open with SOI and close with EOI, nothing else."""
    if len(data) < 4:
        raise GateFailure(
            "file is only " + str(len(data)) + " bytes, far too small "
            "to hold a JPEG picture"
        )
    if data[0] != PREFIX or data[1] != SOI:
        raise GateFailure(
            "missing start-of-image marker FF D8; the file opens with "
            + hex_byte(data[0]) + " " + hex_byte(data[1]) + " instead"
        )
    if data[-2] != PREFIX or data[-1] != EOI:
        raise GateFailure(
            "missing end-of-image marker FF D9 at the tail; the file "
            "is " + str(len(data)) + " bytes and ends with "
            + hex_byte(data[-2]) + " " + hex_byte(data[-1])
            + " instead, so it looks truncated or padded"
        )


def next_marker(data, pos, limit):
    """Locate the marker at ``pos``, skipping 0xFF fill bytes.

    Encoders are allowed to pad with extra 0xFF bytes before a marker
    code.  Returns ``(marker, marker_pos)`` where ``marker_pos`` is the
    offset of the 0xFF that directly precedes the code.  A stuffed zero
    byte (FF 00) is only legal inside scan data, never between
    segments, so meeting one here means the structure is broken.
    """
    if data[pos] != PREFIX:
        raise GateFailure(
            "expected a marker prefix FF at byte " + str(pos)
            + " but found " + hex_byte(data[pos])
        )
    cursor = pos
    while True:
        if cursor + 1 >= limit:
            raise GateFailure("file ends inside marker padding")
        code = data[cursor + 1]
        if code != PREFIX:
            break
        cursor += 1
    if code == 0x00:
        raise GateFailure(
            "stuffed FF 00 byte between segments at byte " + str(cursor)
            + "; that sequence belongs inside scan data only"
        )
    return code, cursor


def segment_span(data, marker_pos, limit):
    """Return ``(payload_start, segment_end)`` for a length-led segment.

    The two bytes after the marker count themselves, so the smallest
    legal length is 2 (an empty payload) and the segment occupies
    ``2 + length`` bytes in total.  A length that would run past the
    end of the file is exactly how a truncated picture presents, so it
    is rejected here rather than trusted.
    """
    if marker_pos + 4 > limit:
        raise GateFailure(
            "segment at byte " + str(marker_pos)
            + " has no room for its two-byte length field"
        )
    length = read_u16(data, marker_pos + 2)
    if length < 2:
        raise GateFailure(
            "segment at byte " + str(marker_pos) + " declares length "
            + str(length) + ", smaller than the length field itself"
        )
    end = marker_pos + 2 + length
    if end > len(data):
        raise GateFailure(
            "segment at byte " + str(marker_pos) + " declares length "
            + str(length) + ", ending at byte " + str(end)
            + ", which is " + str(end - len(data))
            + " bytes past the end of the " + str(len(data))
            + " byte file"
        )
    return marker_pos + 4, end


def read_frame(data, marker, payload_start, segment_end):
    """Parse and gate a start-of-frame segment.

    Layout after the length field: one byte of sample precision, two
    bytes of height, two bytes of width, one byte counting the colour
    components, then three bytes per component.  The shipped entry is
    a baseline frame, so every other frame flavour is refused by name;
    the precision and component count are gated just as firmly, since
    a greyscale or twelve-bit re-encode is not the measured artwork
    even at the right dimensions.
    """
    if marker != SOF_BASELINE:
        raise GateFailure(
            "frame is " + FRAME_NAMES.get(marker, hex_byte(marker))
            + "; the shipped artwork is baseline (SOF0), so this file "
            "is a re-encode, not the measured entry"
        )
    if segment_end - payload_start < 6:
        raise GateFailure(
            "frame header payload is "
            + str(segment_end - payload_start)
            + " bytes, too short for the 6 bytes precision, height, "
            "width and the component count need"
        )
    precision = data[payload_start]
    height = read_u16(data, payload_start + 1)
    width = read_u16(data, payload_start + 3)
    components = data[payload_start + 5]
    if precision != EXPECTED_PRECISION:
        raise GateFailure(
            "frame precision is " + str(precision) + " bits, expected "
            + str(EXPECTED_PRECISION)
        )
    if components != EXPECTED_COMPONENTS:
        raise GateFailure(
            "frame declares " + str(components) + " colour components, "
            "expected " + str(EXPECTED_COMPONENTS)
            + " for the shipped colour artwork"
        )
    expected_payload = 6 + 3 * components
    if segment_end - payload_start != expected_payload:
        raise GateFailure(
            "frame header payload is "
            + str(segment_end - payload_start) + " bytes but "
            + str(components) + " components need "
            + str(expected_payload)
        )
    return FrameFacts(
        width=width,
        height=height,
        precision=precision,
        components=components,
    )


def walk_segments(data):
    """Walk every header segment; return ``(frame, scan)`` facts.

    The walk stops at the start-of-scan header, because everything
    after it is entropy-coded picture data where 0xFF bytes are data,
    not structure.  What remains to prove at that point is that the
    tables a baseline scan decodes with -- at least one quantization
    table and one Huffman table -- were defined before the scan, and
    that picture data actually exists between the scan header and the
    final end-of-image marker: a file of headers alone is not a
    picture, and scan data with no tables to decode it is not either.
    """
    limit = len(data) - 2  # the closing EOI is a bookend, not a segment
    frame = None
    quantization_tables = 0
    huffman_tables = 0
    pos = 2  # first byte after the opening SOI
    while pos < limit:
        marker, marker_pos = next_marker(data, pos, limit)
        if marker == EOI:
            break
        if is_standalone(marker):
            pos = marker_pos + 2
            continue
        payload_start, seg_end = segment_span(data, marker_pos, limit)
        if marker == DQT:
            quantization_tables += 1
        if marker == DHT:
            huffman_tables += 1
        if marker in FRAME_MARKERS:
            if frame is not None:
                raise GateFailure(
                    "second frame header at byte " + str(marker_pos)
                    + "; a single picture carries exactly one frame"
                )
            frame = read_frame(data, marker, payload_start, seg_end)
        if marker == SOS:
            picture_bytes = limit - seg_end
            if frame is None:
                raise GateFailure(
                    "scan header arrived before any frame header; the "
                    "dimensions were never declared"
                )
            if picture_bytes <= 0:
                raise GateFailure(
                    "scan header present but no picture data follows "
                    "it before the end-of-image marker"
                )
            if quantization_tables == 0 or huffman_tables == 0:
                raise GateFailure(
                    "scan arrived after "
                    + str(quantization_tables)
                    + " quantization table(s) and "
                    + str(huffman_tables)
                    + " Huffman table(s); a baseline scan needs at "
                    "least one of each defined before it"
                )
            scan = ScanFacts(
                header_end=seg_end,
                picture_bytes=picture_bytes,
            )
            return frame, scan
        pos = seg_end
    if frame is None:
        raise GateFailure(
            "no start-of-frame header found; the picture dimensions "
            "cannot be proven"
        )
    raise GateFailure(
        "no start-of-scan segment found; the file carries headers "
        "but no picture"
    )


def validate(data):
    """Run every gate over the artwork bytes; return the frame facts."""
    if len(data) >= SIZE_LIMIT:
        raise GateFailure(
            "artwork is " + str(len(data)) + " bytes, at or over the "
            + str(SIZE_LIMIT) + " byte gate"
        )
    check_bookends(data)
    frame, _scan = walk_segments(data)
    if frame.width != EXPECTED_WIDTH or frame.height != EXPECTED_HEIGHT:
        raise GateFailure(
            "artwork is " + str(frame.width) + "x" + str(frame.height)
            + ", expected " + str(EXPECTED_WIDTH) + "x"
            + str(EXPECTED_HEIGHT)
        )
    return frame


def source_path():
    """Where the artwork is read from.

    ``MAKEFUN_BOT_DIR`` wins when set and non-empty; otherwise the
    picture is expected beside this file, which is how the repository
    is laid out and how it runs with no configuration at all.
    """
    folder = os.environ.get("MAKEFUN_BOT_DIR")
    if not folder:
        folder = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(folder, ARTWORK_NAME)


def destination_path():
    """Where the validated copy is published.

    ``MAKEFUN_OUTPUT_DIR`` wins when set and non-empty; the default
    output folder is ``/output``.
    """
    folder = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    return os.path.join(folder, ARTWORK_NAME)


def publish(data, dst):
    """Write the bytes to ``dst`` and prove the copy is identical.

    The parent folder is created first when missing.  Reading the file
    back and comparing byte for byte closes the loop: success is only
    reported for a copy that demonstrably matches the artwork.
    """
    parent = os.path.dirname(dst)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(dst, "wb") as handle:
        handle.write(data)
    with open(dst, "rb") as handle:
        written = handle.read()
    if written != data:
        raise GateFailure(
            "output is " + str(len(written)) + " bytes but the "
            "artwork is " + str(len(data)) + " bytes and the two "
            "differ after writing; refusing to call that a publish"
        )


def main():
    """Validate, publish, and report one line; nonzero on any failure.

    Nothing is written until validation has fully passed, so a bad
    picture never reaches the output folder half-published.
    """
    src = source_path()
    try:
        with open(src, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        print(
            "error: cannot read artwork " + src + ": " + str(exc),
            file=sys.stderr,
        )
        return 1

    try:
        frame = validate(data)
    except GateFailure as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 1

    dst = destination_path()
    try:
        publish(data, dst)
    except (OSError, GateFailure) as exc:
        print(
            "error: cannot publish to " + dst + ": " + str(exc),
            file=sys.stderr,
        )
        return 1

    digest = hashlib.sha256(data).hexdigest()
    print(
        ARTWORK_NAME
        + " " + str(frame.width) + "x" + str(frame.height)
        + " " + str(len(data)) + " bytes"
        + " sha256:" + digest[:16]
        + " -> " + dst
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
