import argparse
import csv
import queue
import struct
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import serial
from serial.tools import list_ports


FRAMES_PER_BATCH = 25
DEFAULT_OUTPUT_DIR = Path(r"C:\Users\yigit\OneDrive\Masaüstü\Bitirme\outputs")

ADC_Y_MIN = 1800
ADC_Y_MAX = 2300
ADC_RANGE_MIN = 0
ADC_RANGE_MAX = 4095
CANVAS_WIDTH = 1280
CANVAS_HEIGHT = 310
PLOT_MARGIN_LEFT = 62
PLOT_MARGIN_RIGHT = 18
PLOT_MARGIN_TOP = 22
PLOT_MARGIN_BOTTOM = 42

MAGIC = b"USND"
HEADER_FORMAT = "<4sIIHH"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)


def format_port(port):
    parts = [port.device]
    if port.description:
        parts.append(port.description)
    if port.manufacturer:
        parts.append(port.manufacturer)
    return " | ".join(parts)


def print_serial_ports():
    ports = list(list_ports.comports())
    if not ports:
        print("No serial ports found.")
        return

    print("Available serial ports:")
    for port in ports:
        print(f"  {format_port(port)}")


def find_serial_port():
    ports = list(list_ports.comports())
    if not ports:
        return None

    preferred_keywords = ("usb serial", "usb seri", "cdc")
    for port in ports:
        text = " ".join(
            str(value).lower()
            for value in (port.device, port.description, port.manufacturer, port.product)
            if value
        )
        if (
            "stlink" not in text
            and "st-link" not in text
            and any(keyword in text for keyword in preferred_keywords)
        ):
            return port.device

    for port in ports:
        text = " ".join(
            str(value).lower()
            for value in (port.device, port.description, port.manufacturer, port.product)
            if value
        )
        if "stlink" not in text and "st-link" not in text:
            return port.device

    return ports[0].device


def safe_csv_name(name):
    cleaned = "".join("_" if char in '<>:"/\\|?*' else char for char in name.strip())
    cleaned = cleaned.strip().strip(".")
    if not cleaned:
        return None
    if not cleaned.lower().endswith(".csv"):
        cleaned += ".csv"
    return cleaned


def read_exact(ser, size):
    data = bytearray()
    while len(data) < size:
        chunk = ser.read(size - len(data))
        if not chunk:
            raise TimeoutError("Serial timeout while reading frame")
        data.extend(chunk)
    return bytes(data)


def read_frame(ser):
    sync = bytearray()
    while True:
        byte = ser.read(1)
        if not byte:
            raise TimeoutError("Waiting for STM frames")
        sync += byte
        if len(sync) > len(MAGIC):
            del sync[0]
        if bytes(sync) == MAGIC:
            break

    rest = read_exact(ser, HEADER_SIZE - len(MAGIC))
    magic, sequence, sample_rate, sample_count, payload_bytes = struct.unpack(
        HEADER_FORMAT, MAGIC + rest
    )
    if magic != MAGIC:
        raise ValueError("Frame magic mismatch")
    if payload_bytes != sample_count * 2:
        raise ValueError(f"Bad payload size: got {payload_bytes}, expected {sample_count * 2}")

    payload = read_exact(ser, payload_bytes)
    samples = list(struct.unpack(f"<{sample_count}H", payload))
    return sequence, sample_rate, samples


def save_batch_csv(output_dir, frames, filename=None):
    output_dir.mkdir(parents=True, exist_ok=True)
    if filename:
        path = output_dir / filename
    else:
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        path = output_dir / f"ultrasonic_batch_{stamp}.csv"

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["batch_index", "frame_sequence", "sample_index", "time_us", "adc_raw"])
        for batch_index, (sequence, sample_rate, samples) in enumerate(frames, start=1):
            for sample_index, value in enumerate(samples):
                time_us = (sample_index / sample_rate) * 1_000_000.0
                writer.writerow([batch_index, sequence, sample_index, f"{time_us:.3f}", value])

    return path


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


def clamp(value, low, high):
    return max(low, min(high, value))


def auto_adc_axis_limits(values):
    values = list(values)
    if not values:
        return ADC_Y_MIN, ADC_Y_MAX

    low = min(values)
    high = max(values)
    span = max(1.0, float(high - low))
    margin = max(20.0, span * 0.15)

    y_min = max(float(ADC_RANGE_MIN), low - margin)
    y_max = min(float(ADC_RANGE_MAX), high + margin)

    if y_max - y_min < 60.0:
        center = (y_min + y_max) / 2.0
        y_min = max(float(ADC_RANGE_MIN), center - 30.0)
        y_max = min(float(ADC_RANGE_MAX), center + 30.0)

    y_min = max(float(ADC_RANGE_MIN), (y_min // 10.0) * 10.0)
    y_max = min(float(ADC_RANGE_MAX), ((y_max + 9.999) // 10.0) * 10.0)
    if y_max <= y_min:
        y_max = min(float(ADC_RANGE_MAX), y_min + 10.0)
    return y_min, y_max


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
    running_sum = 0.0
    pending = []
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


def envelope_frames(frames):
    sample_count = min(len(samples) for _, _, samples in frames)
    envelopes = []
    for _sequence, sample_rate, samples in frames:
        envelopes.append(envelope_for_samples(samples[:sample_count], sample_rate))

    mean_envelope = []
    peak_envelope = []
    for sample_index in range(sample_count):
        values = [envelope[sample_index] for envelope in envelopes]
        mean_envelope.append(sum(values) / len(values))
        peak_envelope.append(max(values))

    return mean_envelope, peak_envelope


class MenuViewer:
    def __init__(self, args):
        self.args = args
        self.serial_port = None
        self.worker = None
        self.continuous_stop = threading.Event()
        self.messages = queue.Queue()

        self.root = tk.Tk()
        self.root.title("STM32 Ultrasonic Menu Viewer")
        self.root.minsize(980, 700)
        self.root.bind("<s>", lambda _event: self.start_batch("s"))
        self.root.bind("<S>", lambda _event: self.start_batch("s"))
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.status = tk.StringVar(value="Hazir. Ustten mod sec.")
        self.port_label = tk.StringVar(value="Port: aranacak")
        self.mode_label = tk.StringVar(value="Mod: 25 orneklem")
        self.sample_rate_choice = tk.StringVar(value="200 kS/s")
        self.fps_choice = tk.StringVar(value="3 fps")

        self._build_ui()
        self.root.after(100, self._poll_messages)

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=(10, 8))
        top.pack(fill=tk.X)

        self.continuous_button = ttk.Button(top, text="Surekli PWM", command=self.start_continuous)
        self.continuous_button.pack(side=tk.LEFT)

        self.batch_mode_button = ttk.Button(top, text="25 Orneklem", command=self.enter_batch_mode)
        self.batch_mode_button.pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(top, text="Ornekleme:").pack(side=tk.LEFT, padx=(16, 4))
        self.sample_rate_combo = ttk.Combobox(
            top,
            textvariable=self.sample_rate_choice,
            values=("200 kS/s", "500 kS/s"),
            width=9,
            state="readonly",
        )
        self.sample_rate_combo.pack(side=tk.LEFT)
        self.sample_rate_combo.bind("<<ComboboxSelected>>", lambda _event: self.send_selected_settings())

        ttk.Label(top, text="FPS:").pack(side=tk.LEFT, padx=(10, 4))
        self.fps_combo = ttk.Combobox(
            top,
            textvariable=self.fps_choice,
            values=("2 fps", "3 fps", "5 fps"),
            width=6,
            state="readonly",
        )
        self.fps_combo.pack(side=tk.LEFT)
        self.fps_combo.bind("<<ComboboxSelected>>", lambda _event: self.send_selected_settings())

        self.start_button = ttk.Button(top, text="Baslat (S)", command=lambda: self.start_batch("s"))
        self.start_button.pack(side=tk.LEFT, padx=(18, 0))

        ttk.Button(top, text="Dosya Ac", command=self.open_csv).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(top, text="Portlari Yazdir", command=print_serial_ports).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(top, text="Cikis", command=self.close).pack(side=tk.RIGHT)

        ttk.Label(top, textvariable=self.port_label).pack(side=tk.LEFT, padx=(16, 0))
        ttk.Label(top, textvariable=self.status).pack(side=tk.LEFT, padx=(16, 0))

        info = ttk.Frame(self.root, padding=(10, 0))
        info.pack(fill=tk.X)
        ttk.Label(info, textvariable=self.mode_label).pack(side=tk.LEFT)
        ttk.Label(info, text="Y ekseni: otomatik min/max + pay").pack(side=tk.LEFT, padx=(18, 0))
        ttk.Label(info, text="8 burst + 2 ters, 40 kHz").pack(side=tk.LEFT, padx=(18, 0))

        self.top_title = ttk.Label(self.root, text="Sinyal", font=("Segoe UI", 13, "bold"))
        self.top_title.pack(pady=(8, 0))
        self.signal_canvas = tk.Canvas(self.root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT, bg="white")
        self.signal_canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 8))

        self.bottom_title = ttk.Label(self.root, text="Zarf genligi", font=("Segoe UI", 13, "bold"))
        self.bottom_title.pack(pady=(4, 0))
        self.envelope_canvas = tk.Canvas(self.root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT, bg="white")
        self.envelope_canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 10))

        self._draw_empty(self.signal_canvas, "Surekli PWM veya 25 orneklem modu sec")
        self._draw_empty(self.envelope_canvas, "Zarf burada cizilecek")

    def _open_serial(self):
        if self.serial_port and self.serial_port.is_open:
            return self.serial_port

        port = self.args.port or find_serial_port()
        if not port:
            raise RuntimeError("COM port bulunamadi. STM USB CDC kablosunu kontrol et.")

        self.port_label.set(f"Port: {port}")
        ser = serial.Serial(port, self.args.baud, timeout=2)
        time.sleep(0.2)
        ser.reset_input_buffer()
        self.serial_port = ser
        return ser

    def _send_command(self, command):
        ser = self._open_serial()
        ser.write(command.encode("ascii"))
        ser.flush()
        return ser

    def selected_sample_command(self):
        return "h" if self.sample_rate_choice.get().startswith("500") else "l"

    def selected_fps_command(self):
        return self.fps_choice.get()[0]

    def send_selected_settings(self):
        if self.worker and self.worker.is_alive() and not self.continuous_stop.is_set():
            pass

        try:
            ser = self._open_serial()
            ser.write(self.selected_sample_command().encode("ascii"))
            ser.write(self.selected_fps_command().encode("ascii"))
            ser.flush()
            self.status.set(f"Ayar gonderildi: {self.sample_rate_choice.get()}, {self.fps_choice.get()}")
        except Exception as exc:
            self.status.set(f"Ayar gonderilemedi: {exc}")

    def _plot_bounds(self, canvas):
        width = max(canvas.winfo_width(), CANVAS_WIDTH)
        height = max(canvas.winfo_height(), CANVAS_HEIGHT)
        return (
            PLOT_MARGIN_LEFT,
            PLOT_MARGIN_TOP,
            width - PLOT_MARGIN_RIGHT,
            height - PLOT_MARGIN_BOTTOM,
        )

    def _x(self, index, sample_count, left, right):
        if sample_count <= 1:
            return left
        return left + (index / (sample_count - 1)) * (right - left)

    def _y(self, value, top, bottom, y_min=ADC_Y_MIN, y_max=ADC_Y_MAX):
        if y_max <= y_min:
            y_max = y_min + 1
        clipped = clamp(value, y_min, y_max)
        scale = (clipped - y_min) / (y_max - y_min)
        return bottom - scale * (bottom - top)

    def _draw_axes(self, canvas, sample_count, sample_rate, y_min=ADC_Y_MIN, y_max=ADC_Y_MAX, y_label="ADC"):
        canvas.delete("all")
        left, top, right, bottom = self._plot_bounds(canvas)
        width = max(canvas.winfo_width(), CANVAS_WIDTH)
        height = max(canvas.winfo_height(), CANVAS_HEIGHT)

        canvas.create_rectangle(left, top, right, bottom, outline="#333333")
        for i in range(6):
            y = top + i * (bottom - top) / 5
            value = y_max - i * (y_max - y_min) / 5
            canvas.create_line(left, y, right, y, fill="#e6e6e6")
            canvas.create_text(left - 8, y, text=f"{value:.0f}", anchor=tk.E, fill="#333333")

        duration_us = ((sample_count - 1) / sample_rate) * 1_000_000.0 if sample_rate else 0.0
        for i in range(6):
            x = left + i * (right - left) / 5
            time_us = i * duration_us / 5
            canvas.create_line(x, top, x, bottom, fill="#eeeeee")
            canvas.create_text(x, bottom + 18, text=f"{time_us:.0f}", anchor=tk.N, fill="#333333")

        canvas.create_text(width / 2, height - 8, text="Time (us)", anchor=tk.S, fill="#333333")
        canvas.create_text(18, (top + bottom) / 2, text=y_label, angle=90, fill="#333333")
        return left, top, right, bottom

    def _draw_empty(self, canvas, text):
        canvas.delete("all")
        canvas.create_text(CANVAS_WIDTH / 2, CANVAS_HEIGHT / 2, text=text, fill="#666666")

    def _line_points(self, samples, left, top, right, bottom, y_min=ADC_Y_MIN, y_max=ADC_Y_MAX):
        sample_count = len(samples)
        step = max(1, sample_count // 1200)
        points = []
        for index in range(0, sample_count, step):
            points.extend((self._x(index, sample_count, left, right), self._y(samples[index], top, bottom, y_min, y_max)))
        if (sample_count - 1) % step:
            points.extend((self._x(sample_count - 1, sample_count, left, right), self._y(samples[-1], top, bottom, y_min, y_max)))
        return points

    def draw_continuous_frame(self, sequence, sample_rate, samples):
        self.top_title.configure(text="Surekli PWM - son frame")
        self.bottom_title.configure(text="Son frame zarf genligi")

        sample_count = len(samples)
        y_min, y_max = auto_adc_axis_limits(samples)
        left, top, right, bottom = self._draw_axes(self.signal_canvas, sample_count, sample_rate, y_min, y_max)
        self.signal_canvas.create_line(
            self._line_points(samples, left, top, right, bottom, y_min, y_max),
            fill="#1f77b4",
            width=1,
        )

        envelope = envelope_for_samples(samples, sample_rate)
        envelope_max = max(envelope) if envelope else 1.0
        envelope_y_max = max(20.0, ((envelope_max + 9.0) // 10.0) * 10.0)
        left, top, right, bottom = self._draw_axes(self.envelope_canvas, sample_count, sample_rate, 0.0, envelope_y_max, "Genlik")
        self.envelope_canvas.create_line(
            self._line_points(envelope, left, top, right, bottom, 0.0, envelope_y_max),
            fill="#111111",
            width=2,
        )

        p2p = max(samples) - min(samples)
        self.status.set(f"Surekli: frame {sequence} | {sample_rate} S/s | p-p: {p2p} ADC | zarf tepe: {envelope_max:.1f} ADC")

    def draw_batch_plots(self, frames, csv_path=None, loaded=False):
        self.top_title.configure(text="25 frame ust uste")
        self.bottom_title.configure(text="25 frame zarf genligi")

        sample_rate = frames[0][1]
        sample_count = min(len(samples) for _, _, samples in frames)
        trimmed_frames = [(seq, rate, samples[:sample_count]) for seq, rate, samples in frames]
        mean_envelope, peak_envelope = envelope_frames(trimmed_frames)
        p2p_values = [max(samples) - min(samples) for _, _, samples in trimmed_frames]
        signal_values = [value for _, _, samples in trimmed_frames for value in samples]

        y_min, y_max = auto_adc_axis_limits(signal_values)
        left, top, right, bottom = self._draw_axes(self.signal_canvas, sample_count, sample_rate, y_min, y_max)
        colors = ["#7aa6d8", "#8fb7df", "#6f9dcc", "#9ec6ea", "#5f8fc0"]
        for index, (_sequence, _sample_rate, samples) in enumerate(trimmed_frames):
            self.signal_canvas.create_line(
                self._line_points(samples, left, top, right, bottom, y_min, y_max),
                fill=colors[index % len(colors)],
                width=1,
            )

        envelope_max = max(peak_envelope) if peak_envelope else 1.0
        envelope_y_max = max(20.0, ((envelope_max + 9.0) // 10.0) * 10.0)
        left, top, right, bottom = self._draw_axes(self.envelope_canvas, sample_count, sample_rate, 0.0, envelope_y_max, "Genlik")
        self.envelope_canvas.create_line(
            self._line_points(peak_envelope, left, top, right, bottom, 0.0, envelope_y_max),
            fill="#d65f5f",
            width=1,
        )
        self.envelope_canvas.create_line(
            self._line_points(mean_envelope, left, top, right, bottom, 0.0, envelope_y_max),
            fill="#111111",
            width=2,
        )
        self.envelope_canvas.create_text(
            right - 10,
            top + 10,
            text="siyah: zarf ortalamasi   kirmizi: tepe zarf",
            anchor=tk.NE,
            fill="#333333",
        )

        name = csv_path.name if csv_path else "batch"
        action = "Acildi" if loaded else "Kaydedildi"
        self.status.set(
            f"{action}: {name} | p-p min/ort/max: "
            f"{min(p2p_values)}/{sum(p2p_values) / len(p2p_values):.1f}/{max(p2p_values)} ADC | "
            f"zarf tepe: {envelope_max:.1f} ADC"
        )

    def start_continuous(self):
        if self.worker and self.worker.is_alive():
            self.status.set("Once calisan islemi bitir veya 25 Orneklem'e gec.")
            return

        self.continuous_stop.clear()
        self.start_button.configure(state=tk.DISABLED)
        self.continuous_button.configure(state=tk.DISABLED)
        self.batch_mode_button.configure(state=tk.NORMAL)
        self.mode_label.set("Mod: surekli PWM")
        self.status.set("STM surekli moda aliniyor...")
        self.worker = threading.Thread(target=self._worker_continuous, daemon=True)
        self.worker.start()

    def _worker_continuous(self):
        try:
            ser = self._open_serial()
            ser.reset_input_buffer()
            ser.write(self.selected_sample_command().encode("ascii"))
            ser.write(self.selected_fps_command().encode("ascii"))
            ser.write(b"c")
            ser.flush()
            while not self.continuous_stop.is_set():
                sequence, sample_rate, samples = read_frame(ser)
                self.messages.put(("continuous", sequence, sample_rate, samples))
        except Exception as exc:
            if not self.continuous_stop.is_set():
                self.messages.put(("error", str(exc)))

    def enter_batch_mode(self):
        self.continuous_stop.set()
        try:
            self._send_command("b")
        except Exception as exc:
            self.status.set(f"Batch moda gecis hatasi: {exc}")
            return

        self.mode_label.set("Mod: 25 orneklem")
        self.status.set("25 orneklem modu hazir. Baslat'a basinca 25 frame alinacak.")
        self.start_button.configure(state=tk.NORMAL)
        self.continuous_button.configure(state=tk.NORMAL)
        self.batch_mode_button.configure(state=tk.NORMAL)

    def start_batch(self, command="s"):
        if self.worker and self.worker.is_alive():
            self.status.set("Once surekli modu durdur veya calisan batch'i bekle.")
            return

        entered_name = simpledialog.askstring(
            "CSV adi",
            "Kaydedilecek CSV adini yaz:",
            initialvalue=datetime.now().strftime("ornek_%Y-%m-%d_%H-%M-%S"),
            parent=self.root,
        )
        if entered_name is None:
            self.status.set("Kayit iptal edildi.")
            return

        filename = safe_csv_name(entered_name)
        if filename is None:
            self.status.set("Gecerli bir dosya adi yazilmadi.")
            return

        output_path = self.args.output_dir / filename
        if output_path.exists() and not messagebox.askyesno(
            "Dosya var",
            f"{filename} zaten var. Uzerine yazilsin mi?",
            parent=self.root,
        ):
            self.status.set("Kayit iptal edildi, dosya zaten var.")
            return

        self.start_button.configure(state=tk.DISABLED)
        self.continuous_button.configure(state=tk.DISABLED)
        self.status.set(f"{filename} icin 25 frame bekleniyor...")
        self.worker = threading.Thread(target=self._worker_batch, args=(command, filename), daemon=True)
        self.worker.start()

    def _worker_batch(self, command, filename):
        try:
            ser = self._open_serial()
            ser.reset_input_buffer()
            ser.write(self.selected_sample_command().encode("ascii"))
            ser.write(self.selected_fps_command().encode("ascii"))
            ser.write(b"b")
            ser.write(command.encode("ascii"))
            ser.flush()

            frames = []
            while len(frames) < self.args.frames:
                sequence, sample_rate, samples = read_frame(ser)
                frames.append((sequence, sample_rate, samples))
                self.messages.put(("status", f"Alindi: {len(frames)}/{self.args.frames} | frame {sequence}"))

            csv_path = save_batch_csv(self.args.output_dir, frames, filename)
            self.messages.put(("batch", frames, csv_path))
        except Exception as exc:
            self.messages.put(("error", str(exc)))

    def open_csv(self):
        path = filedialog.askopenfilename(
            title="Ultrasonic CSV sec",
            initialdir=str(self.args.output_dir),
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            parent=self.root,
        )
        if not path:
            return

        try:
            frames = load_batch_csv(path)
            self.draw_batch_plots(frames, Path(path), loaded=True)
        except Exception as exc:
            messagebox.showerror("CSV okunamadi", str(exc), parent=self.root)

    def _poll_messages(self):
        try:
            while True:
                message = self.messages.get_nowait()
                kind = message[0]
                if kind == "status":
                    self.status.set(message[1])
                elif kind == "continuous":
                    self.draw_continuous_frame(message[1], message[2], message[3])
                elif kind == "batch":
                    self.draw_batch_plots(message[1], message[2])
                    self.start_button.configure(state=tk.NORMAL)
                    self.continuous_button.configure(state=tk.NORMAL)
                elif kind == "error":
                    self.status.set(f"Hata: {message[1]}")
                    self.start_button.configure(state=tk.NORMAL)
                    self.continuous_button.configure(state=tk.NORMAL)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_messages)

    def close(self):
        self.continuous_stop.set()
        try:
            if self.serial_port and self.serial_port.is_open:
                try:
                    self.serial_port.write(b"b")
                    self.serial_port.flush()
                except Exception:
                    pass
                self.serial_port.close()
        finally:
            self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    parser = argparse.ArgumentParser(
        description="STM32 ultrasonic combined menu: continuous or 25-frame batch"
    )
    parser.add_argument("--port", help="Serial port, for example COM7")
    parser.add_argument("--baud", type=int, default=115200, help="Ignored by USB CDC, kept for compatibility")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--frames", type=int, default=FRAMES_PER_BATCH)
    parser.add_argument("--list-ports", action="store_true", help="List serial ports and exit")
    args = parser.parse_args()

    if args.list_ports:
        print_serial_ports()
        return 0

    print(f"CSV output: {args.output_dir}")
    print_serial_ports()
    MenuViewer(args).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
