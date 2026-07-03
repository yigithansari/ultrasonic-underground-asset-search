import csv
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


DEFAULT_OUTPUT_DIR = Path(r"C:\Users\yigit\OneDrive\Masaüstü\Bitirme\outputs")

CANVAS_WIDTH = 1280
CANVAS_HEIGHT = 330
PLOT_MARGIN_LEFT = 72
PLOT_MARGIN_RIGHT = 22
PLOT_MARGIN_TOP = 24
PLOT_MARGIN_BOTTOM = 44


def load_batch_csv(path):
    frames_by_index = {}
    sequences = {}
    sample_rates = {}
    previous_time_by_index = {}

    with Path(path).open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        required = {"batch_index", "frame_sequence", "sample_index", "time_us", "adc_raw"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("Bu CSV beklenen ultrasonic batch formatinda degil.")

        for row in reader:
            batch_index = int(row["batch_index"])
            sequence = int(row["frame_sequence"])
            sample_index = int(row["sample_index"])
            time_us = float(row["time_us"])
            adc_raw = int(float(row["adc_raw"]))

            samples = frames_by_index.setdefault(batch_index, [])
            while len(samples) <= sample_index:
                samples.append(0)
            samples[sample_index] = adc_raw
            sequences[batch_index] = sequence

            previous_time = previous_time_by_index.get(batch_index)
            if previous_time is not None and sample_index == 1:
                dt_us = time_us - previous_time
                if dt_us > 0:
                    sample_rates[batch_index] = round(1_000_000.0 / dt_us)
            previous_time_by_index[batch_index] = time_us

    frames = []
    for batch_index in sorted(frames_by_index):
        sample_rate = sample_rates.get(batch_index, 200_000)
        frames.append((sequences.get(batch_index, batch_index), sample_rate, frames_by_index[batch_index]))

    if not frames:
        raise ValueError("CSV icinde frame bulunamadi.")
    return frames


def frame_baseline(samples):
    if not samples:
        return 0.0
    sorted_samples = sorted(samples)
    midpoint = len(sorted_samples) // 2
    if len(sorted_samples) % 2:
        return float(sorted_samples[midpoint])
    return (sorted_samples[midpoint - 1] + sorted_samples[midpoint]) / 2.0


def moving_average(values, window_size):
    if window_size <= 1 or not values:
        return list(values)

    window_size = min(window_size, len(values))
    result = []
    pending = []
    running_sum = 0.0
    for value in values:
        pending.append(value)
        running_sum += value
        if len(pending) > window_size:
            running_sum -= pending.pop(0)
        result.append(running_sum / len(pending))
    return result


def envelope_for_samples(samples, sample_rate):
    carrier_hz = 40_000
    samples_per_cycle = max(1, round(sample_rate / carrier_hz)) if sample_rate else 5
    smoothing_window = max(5, samples_per_cycle * 3)
    baseline = frame_baseline(samples)
    rectified = [abs(value - baseline) for value in samples]
    return moving_average(rectified, smoothing_window)


def mean_envelope(frames):
    sample_count = min(len(samples) for _, _, samples in frames)
    sample_rate = frames[0][1]
    envelopes = []

    for _sequence, frame_sample_rate, samples in frames:
        envelopes.append(envelope_for_samples(samples[:sample_count], frame_sample_rate))

    mean = []
    for sample_index in range(sample_count):
        values = [envelope[sample_index] for envelope in envelopes]
        mean.append(sum(values) / len(values))

    times_us = [(index / sample_rate) * 1_000_000.0 for index in range(sample_count)]
    return times_us, mean


def interpolate(xs, ys, x):
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]

    lo = 0
    hi = len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid

    span = xs[hi] - xs[lo]
    if span <= 0:
        return ys[lo]
    ratio = (x - xs[lo]) / span
    return ys[lo] + ratio * (ys[hi] - ys[lo])


def resample_pair(times_a, values_a, times_b, values_b):
    end_time = min(times_a[-1], times_b[-1])
    count = max(2, min(max(len(times_a), len(times_b)), 5000))
    grid = [(index / (count - 1)) * end_time for index in range(count)]
    a = [interpolate(times_a, values_a, x) for x in grid]
    b = [interpolate(times_b, values_b, x) for x in grid]
    return grid, a, b


def clamp(value, low, high):
    return max(low, min(high, value))


def auto_axis_limits(values, min_span, margin_ratio=0.15, symmetric=False):
    values = list(values)
    if not values:
        if symmetric:
            return -min_span / 2.0, min_span / 2.0
        return 0.0, min_span

    if symmetric:
        peak = max(max(abs(value) for value in values), min_span / 2.0)
        limit = peak * (1.0 + margin_ratio)
        limit = max(min_span / 2.0, ((limit + 4.999) // 5.0) * 5.0)
        return -limit, limit

    low = min(values)
    high = max(values)
    span = max(1.0, high - low)
    margin = max(min_span * 0.2, span * margin_ratio)
    y_min = low - margin
    y_max = high + margin

    if y_max - y_min < min_span:
        center = (y_min + y_max) / 2.0
        y_min = center - min_span / 2.0
        y_max = center + min_span / 2.0

    y_min = (y_min // 5.0) * 5.0
    y_max = ((y_max + 4.999) // 5.0) * 5.0
    if y_max <= y_min:
        y_max = y_min + min_span
    return y_min, y_max


class CsvCompareApp:
    def __init__(self):
        self.path_a = None
        self.path_b = None

        self.root = tk.Tk()
        self.root.title("25 Frame CSV Karsilastirici")
        self.root.minsize(980, 700)

        self.status = tk.StringVar(value="Iki CSV sec, sonra Karsilastir'a bas.")
        self.label_a = tk.StringVar(value="1. CSV: secilmedi")
        self.label_b = tk.StringVar(value="2. CSV: secilmedi")

        self._build_ui()

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=(10, 8))
        top.pack(fill=tk.X)

        ttk.Button(top, text="1. CSV Sec", command=lambda: self.choose_file(1)).pack(side=tk.LEFT)
        ttk.Button(top, text="2. CSV Sec", command=lambda: self.choose_file(2)).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(top, text="Karsilastir", command=self.compare).pack(side=tk.LEFT, padx=(16, 0))
        ttk.Button(top, text="Cikis", command=self.root.destroy).pack(side=tk.RIGHT)

        info = ttk.Frame(self.root, padding=(10, 0))
        info.pack(fill=tk.X)
        ttk.Label(info, textvariable=self.label_a).pack(side=tk.LEFT)
        ttk.Label(info, textvariable=self.label_b).pack(side=tk.LEFT, padx=(20, 0))

        ttk.Label(self.root, textvariable=self.status, padding=(10, 6)).pack(fill=tk.X)

        ttk.Label(self.root, text="Zarf ortalamalari ust uste", font=("Segoe UI", 13, "bold")).pack(pady=(4, 0))
        self.overlay_canvas = tk.Canvas(self.root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT, bg="white")
        self.overlay_canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 8))

        ttk.Label(self.root, text="Fark: 2. CSV - 1. CSV", font=("Segoe UI", 13, "bold")).pack(pady=(4, 0))
        self.diff_canvas = tk.Canvas(self.root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT, bg="white")
        self.diff_canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 10))

        self._draw_empty(self.overlay_canvas, "CSV'ler secilince burada iki zarf ust uste cizilecek")
        self._draw_empty(self.diff_canvas, "Fark grafigi burada cizilecek")

    def choose_file(self, slot):
        path = filedialog.askopenfilename(
            title=f"{slot}. CSV sec",
            initialdir=str(DEFAULT_OUTPUT_DIR),
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            parent=self.root,
        )
        if not path:
            return

        if slot == 1:
            self.path_a = Path(path)
            self.label_a.set(f"1. CSV: {self.path_a.name}")
        else:
            self.path_b = Path(path)
            self.label_b.set(f"2. CSV: {self.path_b.name}")

    def _plot_bounds(self, canvas):
        width = max(canvas.winfo_width(), CANVAS_WIDTH)
        height = max(canvas.winfo_height(), CANVAS_HEIGHT)
        return (
            PLOT_MARGIN_LEFT,
            PLOT_MARGIN_TOP,
            width - PLOT_MARGIN_RIGHT,
            height - PLOT_MARGIN_BOTTOM,
        )

    def _x(self, value, x_min, x_max, left, right):
        if x_max <= x_min:
            return left
        return left + ((value - x_min) / (x_max - x_min)) * (right - left)

    def _y(self, value, y_min, y_max, top, bottom):
        if y_max <= y_min:
            y_max = y_min + 1
        clipped = clamp(value, y_min, y_max)
        return bottom - ((clipped - y_min) / (y_max - y_min)) * (bottom - top)

    def _draw_axes(self, canvas, x_max, y_min, y_max, y_label):
        canvas.delete("all")
        left, top, right, bottom = self._plot_bounds(canvas)
        width = max(canvas.winfo_width(), CANVAS_WIDTH)
        height = max(canvas.winfo_height(), CANVAS_HEIGHT)

        canvas.create_rectangle(left, top, right, bottom, outline="#333333")
        for i in range(6):
            y = top + i * (bottom - top) / 5
            value = y_max - i * (y_max - y_min) / 5
            canvas.create_line(left, y, right, y, fill="#e6e6e6")
            canvas.create_text(left - 8, y, text=f"{value:.1f}", anchor=tk.E, fill="#333333")

        for i in range(6):
            x = left + i * (right - left) / 5
            time_us = i * x_max / 5
            canvas.create_line(x, top, x, bottom, fill="#eeeeee")
            canvas.create_text(x, bottom + 18, text=f"{time_us:.0f}", anchor=tk.N, fill="#333333")

        canvas.create_text(width / 2, height - 8, text="Time (us)", anchor=tk.S, fill="#333333")
        canvas.create_text(18, (top + bottom) / 2, text=y_label, angle=90, fill="#333333")
        return left, top, right, bottom

    def _line_points(self, times, values, x_max, y_min, y_max, left, top, right, bottom):
        step = max(1, len(values) // 1400)
        points = []
        for index in range(0, len(values), step):
            points.extend((
                self._x(times[index], 0.0, x_max, left, right),
                self._y(values[index], y_min, y_max, top, bottom),
            ))
        if (len(values) - 1) % step:
            points.extend((
                self._x(times[-1], 0.0, x_max, left, right),
                self._y(values[-1], y_min, y_max, top, bottom),
            ))
        return points

    def _draw_empty(self, canvas, text):
        canvas.delete("all")
        canvas.create_text(CANVAS_WIDTH / 2, CANVAS_HEIGHT / 2, text=text, fill="#666666")

    def compare(self):
        if not self.path_a or not self.path_b:
            messagebox.showwarning("Eksik CSV", "Once iki CSV dosyasi sec.", parent=self.root)
            return

        try:
            times_a, env_a = mean_envelope(load_batch_csv(self.path_a))
            times_b, env_b = mean_envelope(load_batch_csv(self.path_b))
            grid, a, b = resample_pair(times_a, env_a, times_b, env_b)
        except Exception as exc:
            messagebox.showerror("CSV okunamadi", str(exc), parent=self.root)
            return

        diff = [b_value - a_value for a_value, b_value in zip(a, b)]
        x_max = grid[-1]

        overlay_y_min, overlay_y_max = auto_axis_limits(a + b, 20.0)
        left, top, right, bottom = self._draw_axes(
            self.overlay_canvas,
            x_max,
            overlay_y_min,
            overlay_y_max,
            "Genlik",
        )
        self.overlay_canvas.create_line(
            self._line_points(grid, a, x_max, overlay_y_min, overlay_y_max, left, top, right, bottom),
            fill="#1f77b4",
            width=2,
        )
        self.overlay_canvas.create_line(
            self._line_points(grid, b, x_max, overlay_y_min, overlay_y_max, left, top, right, bottom),
            fill="#d65f5f",
            width=2,
        )
        self.overlay_canvas.create_text(
            right - 10,
            top + 10,
            text=f"mavi: {self.path_a.name}   kirmizi: {self.path_b.name}",
            anchor=tk.NE,
            fill="#333333",
        )

        max_abs_diff = max(max(abs(value) for value in diff), 1.0)
        diff_y_min, diff_y_max = auto_axis_limits(diff, 20.0, symmetric=True)
        left, top, right, bottom = self._draw_axes(self.diff_canvas, x_max, diff_y_min, diff_y_max, "Fark")
        zero_y = self._y(0.0, diff_y_min, diff_y_max, top, bottom)
        self.diff_canvas.create_line(left, zero_y, right, zero_y, fill="#777777", dash=(4, 3))
        self.diff_canvas.create_line(
            self._line_points(grid, diff, x_max, diff_y_min, diff_y_max, left, top, right, bottom),
            fill="#111111",
            width=2,
        )

        self.status.set(
            f"Karsilastirildi: {self.path_a.name} vs {self.path_b.name} | "
            f"maks fark: {max_abs_diff:.1f} ADC"
        )

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    CsvCompareApp().run()
