"""Shiba Barista Latte Art Sprint - entry publisher.

The artwork shipped beside this program (entry.png, holding JPEG bytes)
shows one clear moment: a Shiba Inu barista behind a wooden cafe counter,
denim apron over a cream shirt and a brown cap, pouring a thin stream of
steamed milk from a stainless pitcher into a large ceramic cup. A crisp
white heart latte art on the crema is readable from a slight high angle.
The dog squints down at the cup through tiny round glasses slipped down
its nose, one bead of sweat on its forehead and the tip of its tongue
poking out in total concentration - the gentle joke of the piece. Warm
window light and a blurred cafe background keep the frame cozy without
competing with the single pour.

This program does no drawing and no network work. Its whole job is to
prove the shipped artwork really is a complete 1024x1024 JPEG under the
1 MiB gate, then copy those exact bytes to the output location and read
them back to confirm the copy is identical. Validation is done by walking
the JPEG marker segments by hand, so no third-party decoder is needed and
a truncated or mislabelled file fails loudly instead of being published.
The frame header is checked just as strictly as the dimensions: the
shipped artwork is a baseline (SOF0) three-component colour JPEG, so a
progressive frame (SOF2) or any other component count is rejected rather
than quietly published in a form the entry never shipped.
"""

import hashlib
import os
import sys

EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
MAX_BYTES = 1048576  # 1 MiB gate, inclusive upper bound is one byte less
ARTWORK_NAME = "entry.png"

# JPEG marker codes (the byte after the 0xFF prefix).
MARKER_SOI = 0xD8   # start of image
MARKER_EOI = 0xD9   # end of image
MARKER_SOS = 0xDA   # start of scan: entropy-coded data follows
MARKER_TEM = 0x01   # temporary, standalone
MARKER_SOF2 = 0xC2  # progressive frame; the shipped artwork is baseline
EXPECTED_COMPONENTS = 3  # colour artwork: three components in the frame
# Start-of-frame markers that carry the picture dimensions. 0xC4 (Huffman
# tables), 0xC8 (reserved) and 0xCC (arithmetic conditioning) sit in the
# same numeric range but are NOT frame headers, so they are excluded.
SOF_MARKERS = frozenset(
    (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
     0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF)
)


class ArtworkError(Exception):
    """Raised when the artwork fails any gate check."""


def _is_standalone(marker):
    # Restart markers RST0-RST7, TEM, SOI and EOI carry no length field.
    return marker == MARKER_TEM or 0xD0 <= marker <= 0xD9


def inspect_jpeg(data):
    """Walk the JPEG structure and return (width, height).

    Raises ArtworkError with a plain-language reason for anything that is
    not a complete JPEG: missing start/end markers, a segment that runs
    past the end of the file, no frame header, no scan data, a progressive
    (SOF2) frame, or a frame whose colour component count is not three.
    """
    if len(data) < 4:
        raise ArtworkError("file is too small to be a JPEG image")
    if data[0] != 0xFF or data[1] != MARKER_SOI:
        raise ArtworkError("missing JPEG start-of-image marker (FF D8)")
    if data[-2] != 0xFF or data[-1] != MARKER_EOI:
        raise ArtworkError("missing JPEG end-of-image marker (FF D9); "
                           "the file looks truncated")

    width = None
    height = None
    saw_scan = False
    pos = 2
    end = len(data) - 2  # the final EOI marker is not a segment
    while pos < end:
        # Every segment starts with 0xFF; encoders may pad with extra 0xFF
        # fill bytes, which are skipped here.
        if data[pos] != 0xFF:
            raise ArtworkError(
                "expected a marker at byte " + str(pos) +
                " but found 0x" + format(data[pos], "02x"))
        marker = data[pos + 1]
        while marker == 0xFF:  # fill byte, keep looking for the real code
            pos += 1
            if pos + 1 >= end:
                raise ArtworkError("file ends inside marker padding")
            marker = data[pos + 1]
        if marker == 0x00:
            raise ArtworkError("stuffed 0xFF byte outside scan data at "
                               "byte " + str(pos))
        if marker == MARKER_EOI:
            break
        if _is_standalone(marker):
            pos += 2
            continue
        if pos + 4 > end:
            raise ArtworkError("segment at byte " + str(pos) +
                               " has no room for its length field")
        seg_len = (data[pos + 2] << 8) | data[pos + 3]
        if seg_len < 2:
            raise ArtworkError("segment at byte " + str(pos) +
                               " declares an impossible length")
        seg_end = pos + 2 + seg_len
        if seg_end > len(data):
            raise ArtworkError("segment at byte " + str(pos) +
                               " runs past the end of the file")
        if marker in SOF_MARKERS:
            # Payload: 1 byte precision, 2 bytes height, 2 bytes width,
            # then 1 byte counting the colour components in the frame.
            if seg_len < 8:
                raise ArtworkError("frame header is too short to hold "
                                   "the picture dimensions and the "
                                   "component count")
            if marker == MARKER_SOF2:
                raise ArtworkError(
                    "progressive JPEG frame (SOF2) found; the shipped "
                    "artwork is baseline, so this file is not the entry "
                    "that was measured")
            components = data[pos + 9]
            if components != EXPECTED_COMPONENTS:
                raise ArtworkError(
                    "frame declares " + str(components) + " colour "
                    "components, expected " + str(EXPECTED_COMPONENTS) +
                    " for the shipped colour artwork")
            height = (data[pos + 5] << 8) | data[pos + 6]
            width = (data[pos + 7] << 8) | data[pos + 8]
        if marker == MARKER_SOS:
            # Everything after the scan header up to the final EOI is
            # entropy-coded picture data. It must actually be present;
            # a header-only file is not a picture.
            scan_bytes = len(data) - 2 - seg_end
            if scan_bytes <= 0:
                raise ArtworkError("scan header present but no picture "
                                   "data follows it")
            saw_scan = True
            break
        pos = seg_end

    if width is None or height is None:
        raise ArtworkError("no start-of-frame header found; dimensions "
                           "cannot be proven")
    if not saw_scan:
        raise ArtworkError("no start-of-scan segment found; the file "
                           "carries headers but no picture")
    return width, height


def artwork_path():
    # MAKEFUN_BOT_DIR lets a harness point at the artwork folder when the
    # program is copied elsewhere; by default the picture sits beside
    # this file, which is how the repo is laid out.
    folder = os.environ.get("MAKEFUN_BOT_DIR")
    if not folder:
        folder = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(folder, ARTWORK_NAME)


def output_path():
    folder = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    return os.path.join(folder, ARTWORK_NAME)


def main():
    src = artwork_path()
    try:
        with open(src, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        print("error: cannot read artwork " + src + ": " + str(exc),
              file=sys.stderr)
        return 1

    try:
        if len(data) >= MAX_BYTES:
            raise ArtworkError(
                "artwork is " + str(len(data)) + " bytes, at or over the "
                + str(MAX_BYTES) + " byte gate")
        width, height = inspect_jpeg(data)
        if width != EXPECTED_WIDTH or height != EXPECTED_HEIGHT:
            raise ArtworkError(
                "artwork is " + str(width) + "x" + str(height) +
                ", expected " + str(EXPECTED_WIDTH) + "x" +
                str(EXPECTED_HEIGHT))
    except ArtworkError as exc:
        # Nothing is written on failure: a bad picture must never reach
        # the output folder half-published.
        print("error: " + str(exc), file=sys.stderr)
        return 1

    dst = output_path()
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as handle:
            handle.write(data)
        with open(dst, "rb") as handle:
            written = handle.read()
    except OSError as exc:
        print("error: cannot write output " + dst + ": " + str(exc),
              file=sys.stderr)
        return 1

    if written != data:
        print("error: output bytes differ from the artwork after writing",
              file=sys.stderr)
        return 1

    digest = hashlib.sha256(data).hexdigest()
    print(ARTWORK_NAME + " " + str(width) + "x" + str(height) + " " +
          str(len(data)) + " bytes sha256:" + digest[:16] + " -> " + dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
