import os
import time
import threading
import tkinter as tk
from tkinter import filedialog, ttk

import cv2
from PIL import Image, ImageDraw, ImageTk

from diff import detect_differences


class DiffApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Visual Diff Detector")
        self.root.geometry("1400x820")
        self.root.minsize(900, 600)

        self.before_path = None
        self.after_path = None
        self.before_img = None
        self.after_img = None
        self.boxes = []
        self.busy = False
        self._left_photo = None
        self._right_photo = None
        self._resize_job = None

        self._build_ui()

    def _build_ui(self):
        toolbar = tk.Frame(self.root, padx=10, pady=10)
        toolbar.pack(side=tk.TOP, fill=tk.X)

        tk.Button(toolbar, text="Load Before…", width=14,
                  command=self.load_before).pack(side=tk.LEFT)
        tk.Button(toolbar, text="Load After…", width=14,
                  command=self.load_after).pack(side=tk.LEFT, padx=(6, 0))

        tk.Label(toolbar, text="Sensitivity").pack(side=tk.LEFT, padx=(24, 6))
        self.sensitivity = tk.IntVar(value=50)
        self.sens_scale = tk.Scale(
            toolbar, from_=0, to=100, orient=tk.HORIZONTAL,
            variable=self.sensitivity, length=240, showvalue=True,
            tickinterval=0, command=self._on_sens_change,
        )
        self.sens_scale.pack(side=tk.LEFT)

        self.compare_btn = tk.Button(
            toolbar, text="Compare", width=14,
            command=self.run_compare,
            bg="#2e7d32", fg="white", activebackground="#1b5e20",
            font=("Segoe UI", 10, "bold"),
        )
        self.compare_btn.pack(side=tk.LEFT, padx=(24, 0))

        tk.Button(toolbar, text="Clear Boxes", width=12,
                  command=self.clear_boxes).pack(side=tk.LEFT, padx=(8, 0))

        self.status = tk.Label(toolbar, text="Load a before and an after image to begin.",
                               font=("Segoe UI", 10), fg="#555")
        self.status.pack(side=tk.RIGHT)

        body = tk.Frame(self.root)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        self.left_frame = self._make_panel(body, "BEFORE")
        self.left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        self.left_canvas = self.left_frame.canvas
        self.left_label = self.left_frame.info

        self.right_frame = self._make_panel(body, "AFTER")
        self.right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))
        self.right_canvas = self.right_frame.canvas
        self.right_label = self.right_frame.info

        self.left_canvas.bind("<Configure>", self._on_canvas_resize)
        self.right_canvas.bind("<Configure>", self._on_canvas_resize)

    def _make_panel(self, parent, title):
        frame = tk.Frame(parent, bd=1, relief=tk.SOLID, bg="#1e1e1e")
        header = tk.Frame(frame, bg="#1e1e1e")
        header.pack(fill=tk.X)
        tk.Label(header, text=title, font=("Segoe UI", 11, "bold"),
                 fg="white", bg="#1e1e1e", pady=6).pack(side=tk.LEFT, padx=10)
        info = tk.Label(header, text="(no image)", fg="#bbb", bg="#1e1e1e",
                        font=("Segoe UI", 9))
        info.pack(side=tk.RIGHT, padx=10)
        canvas = tk.Canvas(frame, bg="#2b2b2b", highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)
        frame.canvas = canvas
        frame.info = info
        return frame

    def _on_sens_change(self, _value):
        pass

    def load_before(self):
        path = self._ask_image()
        if not path:
            return
        img = cv2.imread(path, cv2.IMREAD_COLOR)
        if img is None:
            self._set_status("Could not read that image.", error=True)
            return
        self.before_path = path
        self.before_img = img
        self.boxes = []
        self.left_label.config(text=self._info_text(path, img))
        self._set_status("Before image loaded.")
        self._redraw()

    def load_after(self):
        path = self._ask_image()
        if not path:
            return
        img = cv2.imread(path, cv2.IMREAD_COLOR)
        if img is None:
            self._set_status("Could not read that image.", error=True)
            return
        self.after_path = path
        self.after_img = img
        self.boxes = []
        self.right_label.config(text=self._info_text(path, img))
        self._set_status("After image loaded.")
        self._redraw()

    def _ask_image(self):
        return filedialog.askopenfilename(
            title="Select an image",
            filetypes=[
                ("Images", "*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff"),
                ("All files", "*.*"),
            ],
        )

    def _info_text(self, path, img):
        name = os.path.basename(path)
        h, w = img.shape[:2]
        return f"{name}  ·  {w}×{h}"

    def clear_boxes(self):
        self.boxes = []
        self._set_status("Cleared.")
        self._redraw()

    def run_compare(self):
        if self.busy:
            return
        if self.before_img is None or self.after_img is None:
            self._set_status("Please load both images first.", error=True)
            return

        self.busy = True
        self.compare_btn.config(state=tk.DISABLED, text="Working…")
        self._set_status("Detecting differences…")

        sens = self.sensitivity.get()
        before = self.before_img
        after = self.after_img

        t = threading.Thread(target=self._worker, args=(before, after, sens), daemon=True)
        t.start()

    def _worker(self, before, after, sens):
        start = time.perf_counter()
        try:
            boxes, _mask = detect_differences(before, after, sensitivity=sens)
        except Exception as e:
            self.root.after(0, self._compare_failed, str(e))
            return
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        self.root.after(0, self._compare_done, boxes, elapsed_ms)

    def _compare_done(self, boxes, elapsed_ms):
        self.busy = False
        self.compare_btn.config(state=tk.NORMAL, text="Compare")
        self.boxes = boxes
        count = len(boxes)
        noun = "region" if count == 1 else "regions"
        self._set_status(f"Found {count} {noun}  ·  {elapsed_ms:.1f} ms")
        self._redraw()

    def _compare_failed(self, message):
        self.busy = False
        self.compare_btn.config(state=tk.NORMAL, text="Compare")
        self._set_status(f"Error: {message}", error=True)

    def _set_status(self, text, error=False):
        color = "#c62828" if error else "#333"
        self.status.config(text=text, fg=color)

    def _on_canvas_resize(self, _event):
        if self._resize_job is not None:
            self.root.after_cancel(self._resize_job)
        self._resize_job = self.root.after(40, self._redraw)

    def _redraw(self):
        self._left_photo = self._draw_to_canvas(self.left_canvas, self.before_img, self.boxes)
        self._right_photo = self._draw_to_canvas(self.right_canvas, self.after_img, self.boxes)

    def _draw_to_canvas(self, canvas, img, boxes):
        canvas.delete("all")
        if img is None:
            return None

        cw = canvas.winfo_width()
        ch = canvas.winfo_height()
        if cw < 2 or ch < 2:
            return None

        ih, iw = img.shape[:2]
        scale = min(cw / iw, ch / ih)
        nw = max(1, int(iw * scale))
        nh = max(1, int(ih * scale))

        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        pil = Image.fromarray(rgb).resize((nw, nh), Image.LANCZOS)

        if boxes:
            draw = ImageDraw.Draw(pil)
            line_w = max(2, int(min(nw, nh) * 0.003))
            for x1, y1, x2, y2 in boxes:
                rx1 = max(0, int(x1 * scale))
                ry1 = max(0, int(y1 * scale))
                rx2 = min(nw - 1, int(x2 * scale))
                ry2 = min(nh - 1, int(y2 * scale))
                draw.rectangle([rx1, ry1, rx2, ry2],
                               outline=(255, 30, 30), width=line_w)
                pad = max(1, line_w // 2)
                if pad > 0 and rx2 - rx1 > 2 * pad and ry2 - ry1 > 2 * pad:
                    draw.rectangle(
                        [rx1 + pad, ry1 + pad, rx2 - pad, ry2 - pad],
                        outline=(255, 230, 0), width=1,
                    )

        photo = ImageTk.PhotoImage(pil)
        ox = (cw - nw) // 2
        oy = (ch - nh) // 2
        canvas.create_image(ox, oy, image=photo, anchor=tk.NW)
        return photo


def main():
    root = tk.Tk()
    try:
        style = ttk.Style(root)
        if "vista" in style.theme_names():
            style.theme_use("vista")
    except tk.TclError:
        pass
    DiffApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
