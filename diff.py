import cv2
import numpy as np


def detect_differences(before, after, sensitivity=50):
    if before is None or after is None:
        return [], None

    h = min(before.shape[0], after.shape[0])
    w = min(before.shape[1], after.shape[1])
    a = before[:h, :w]
    b = after[:h, :w]

    max_dim = 1600
    scale = 1.0
    if max(h, w) > max_dim:
        scale = max_dim / max(h, w)
        new_w = int(round(w * scale))
        new_h = int(round(h * scale))
        a_proc = cv2.resize(a, (new_w, new_h), interpolation=cv2.INTER_AREA)
        b_proc = cv2.resize(b, (new_w, new_h), interpolation=cv2.INTER_AREA)
    else:
        a_proc = a
        b_proc = b

    a_blur = cv2.GaussianBlur(a_proc, (5, 5), 0)
    b_blur = cv2.GaussianBlur(b_proc, (5, 5), 0)

    diff_color = cv2.absdiff(a_blur, b_blur)
    diff = np.max(diff_color, axis=2).astype(np.uint8)

    sensitivity = max(0, min(100, int(sensitivity)))
    threshold = int(round(65 - sensitivity * 0.55))
    threshold = max(8, threshold)

    _, mask = cv2.threshold(diff, threshold, 255, cv2.THRESH_BINARY)

    proc_h, proc_w = mask.shape
    short_side = min(proc_h, proc_w)
    kernel_size = max(3, int(short_side * 0.008))
    if kernel_size % 2 == 0:
        kernel_size += 1
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_size, kernel_size))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.dilate(mask, kernel, iterations=1)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    min_area_ratio = 0.00008 - (sensitivity / 100.0) * 0.00006
    min_area = max(12, int(proc_h * proc_w * min_area_ratio))

    boxes = []
    for c in contours:
        if cv2.contourArea(c) < min_area:
            continue
        x, y, bw, bh = cv2.boundingRect(c)
        boxes.append([x, y, x + bw, y + bh])

    merge_gap = max(6, int(short_side * 0.012))
    boxes = _merge_boxes(boxes, gap=merge_gap)

    if scale != 1.0:
        inv = 1.0 / scale
        boxes = [[int(round(x1 * inv)), int(round(y1 * inv)),
                  int(round(x2 * inv)), int(round(y2 * inv))]
                 for x1, y1, x2, y2 in boxes]

    boxes.sort(key=lambda b: (b[1], b[0]))

    return boxes, mask


def _merge_boxes(boxes, gap=10):
    if not boxes:
        return []

    boxes = [list(b) for b in boxes]
    changed = True
    while changed:
        changed = False
        merged_list = []
        used = [False] * len(boxes)
        for i in range(len(boxes)):
            if used[i]:
                continue
            x1, y1, x2, y2 = boxes[i]
            used[i] = True
            for j in range(i + 1, len(boxes)):
                if used[j]:
                    continue
                bx1, by1, bx2, by2 = boxes[j]
                if (x1 - gap <= bx2 and bx1 - gap <= x2 and
                        y1 - gap <= by2 and by1 - gap <= y2):
                    x1 = min(x1, bx1)
                    y1 = min(y1, by1)
                    x2 = max(x2, bx2)
                    y2 = max(y2, by2)
                    used[j] = True
                    changed = True
            merged_list.append([x1, y1, x2, y2])
        boxes = merged_list

    return boxes
