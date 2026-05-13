# Visual Diff Detector

A small desktop app that takes two images (before / after) and highlights the
regions that changed. It draws bounding boxes around the differences in both
panels and reports how long the diff took to compute.

Built with Python, OpenCV and Tkinter.

## Requirements

- Python 3.9+ (tested on 3.11)
- The packages listed in `requirements.txt`

Tkinter ships with the standard Python installer on Windows and macOS. On most
Linux distros it is provided by the `python3-tk` package.

## How to run

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Then:

1. Click **Load Before…** and pick the first image.
2. Click **Load After…** and pick the second image.
3. Adjust the **Sensitivity** slider if you want (50 is a good default).
4. Click **Compare**.

The detected regions are outlined in both panels and the status bar shows the
number of regions and the processing time in milliseconds.

## How the diff works

The algorithm is intentionally simple and fast so it can scale to large
screenshots. The steps are:

1. **Align dimensions.** If the two images are not exactly the same size, the
   overlapping top-left region is used (`min(h1, h2) × min(w1, w2)`). This
   handles slightly different image dimensions gracefully.
2. **Downsample for speed.** Images longer than 1600 px on the longest side are
   resized with `INTER_AREA`. The detected boxes are scaled back to the
   original coordinate space at the end. This keeps even multi-megapixel
   screenshots responsive without sacrificing much accuracy.
3. **Gaussian blur (5×5).** Smooths sub-pixel and anti-aliasing noise so that
   font hinting differences and JPEG artefacts don't show up as fake regions.
4. **Per-channel absolute difference.** `cv2.absdiff` is run on the BGR images
   and the maximum across channels is taken. This is important — a red pixel
   replaced by a blue pixel of equal luminance would be invisible in plain
   grayscale, but the per-channel max catches it.
5. **Threshold.** Pixels above the sensitivity-controlled threshold are kept.
6. **Morphological close + dilate.** A small kernel (about 0.8% of the short
   side) is used to merge clusters of changed pixels into single regions and to
   close one-pixel gaps inside changed shapes.
7. **Contour detection.** External contours are extracted from the binary mask.
8. **Small-area filter.** Contours below a sensitivity-dependent minimum area
   are dropped. This is the main noise filter.
9. **Box merge.** Bounding boxes that overlap, touch, or sit within ~1% of the
   short side of each other are merged. Without this you would get many small
   boxes around what is really one object (e.g. dotted letters).
10. **Rescale boxes** to the original image resolution.

The work happens on a background thread so the UI stays responsive while
processing.

## How the sensitivity control works

The slider goes from **0 (least sensitive)** to **100 (most sensitive)** and
tunes two things at once:

- **Pixel-difference threshold.** At sensitivity 0 a pixel must differ by ~65
  (on a 0–255 scale) to count; at sensitivity 100 it only needs to differ by
  ~10. Lower threshold = more pixels survive = more regions detected.
- **Minimum region area.** At high sensitivity the minimum area shrinks so
  that 5–10 pixel changes are kept; at low sensitivity it grows so that only
  bigger, more obvious changes show up.

In practice:

- Move the slider **down** when you see noisy boxes (compression artefacts,
  anti-aliasing).
- Move the slider **up** when very small differences are being missed.

## How processing time is measured

`time.perf_counter()` is sampled immediately before the call to
`detect_differences` on the worker thread and immediately after it returns.
The reported value is the wall-clock time in milliseconds for the diff
computation itself (image alignment, resize, blur, diff, threshold,
morphology, contour extraction and box merging). Rendering the result to the
canvases is **not** included — that is a UI concern and varies with window
size, not with the algorithm.

## Known limitations

- **No registration.** If the after image is shifted by even a few pixels
  relative to the before image (different scroll position, browser zoom level,
  retina/non-retina render), the algorithm reports the entire shifted area as
  changed. A proper visual regression tool would run feature-point alignment
  first; that was out of scope for a 4-hour exercise.
- **Different dimensions are cropped, not aligned.** If two screenshots differ
  in size because content was added/removed, only the overlapping top-left
  region is compared. The bottom edge of a long-scroll screenshot will not be
  inspected unless both images extend that far.
- **No perceptual model.** It does not use SSIM or LAB-space distance, so a
  uniform brightness shift across an entire image (e.g. a global gamma change)
  registers as a giant single change region. Sensitivity has to be dropped in
  that situation.
- **Boxes can over-merge.** Two genuinely separate small changes that sit close
  together will be reported as one larger box. The merge gap is tuned for the
  common case where one logical change splits into multiple contours; tuning
  it lower would split real objects.
- **Single-resolution processing.** For images larger than 1600 px on the long
  side the diff runs on a downsampled copy. Sub-pixel changes on a 4K image
  may not be picked up. Disable the resize cap in `diff.py` if you need exact
  full-resolution work.
- **No GPU acceleration.** Everything runs on CPU via OpenCV. Even so, a
  1920×1080 pair typically diffs in well under 100 ms on a laptop.

## AI tools used

I used Claude (Anthropic) as a coding assistant while drafting the
algorithm and the Tkinter scaffolding. All code was reviewed, adjusted and
tested by hand before committing.
