import argparse
import queue
import struct
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import serial
from serial.tools import list_ports


DEFAULT_OUTPUT_DIR = Path(r"C:\Users\yigit\OneDrive\Masaüstü\Bitirme\outputs")

ADC_Y_MIN = 1800
ADC_Y_MAX = 2300
CANVAS_WIDTH = 1280
CANVAS_HEIGHT = 620
PLOT_MARGIN_LEFT = 62
PLOT_MARGIN_RIGHT = 18
PLOT_MARGIN_TOP = 26
PLOT_MARGIN_BOTTOM = 44

MAGIC = b"USND"
HEADER_FORMAT = "<4sIIHH"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)


def format_port(port):
    details = [port.device]
    if port.description:
        details.append(port.description)
    if port.manufacturer:
        details.append(port.manufacturer)
    return " | ".join(details)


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


def clamp(value, low, high):
    return max(low, min(high, value))


class ContinuousViewer:
    def __init__(self, args):
        self.args = args
        self.serial_port = None
        self.reader_thread = None
        self.running = False
        self.messages = queue.Queue()

        self.root = tk.Tk()
        self.root.title("STM32 Ultrasonic Continuous Viewer")
        self.root.minsize(980, 640)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.status = tk.StringVar(value="Hazir.")
        self.port_label = tk.StringVar(value="Port: aranacak")

        self._build_ui()
        self.root.after(100, self._poll_messages)
        self.start()

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=(10, 8))
        top.pack(fill=tk.X)

        self.start_button = ttk.Button(top, text="Baslat", command=self.start)
        self.start_button.pack(side=tk.LEFT)
        self.stop_button = ttk.Button(top, text="Durdur", command=self.stop)
        self.stop_button.pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(top, text="Portlari Yazdir", command=print_serial_ports).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(top, text="Cikis", command=self.close).pack(side=tk.RIGHT)

        ttk.Label(top, textvariable=self.port_label).pack(side=tk.LEFT, padx=(16, 0))
        ttk.Label(top, textvariable=self.status).pack(side=tk.LEFT, padx=(16, 0))

        limits = ttk.Frame(self.root, padding=(10, 0))
        limits.pack(fill=tk.X)
        ttk.Label(limits, text=f"Y ekseni sabit: {ADC_Y_MIN} - {ADC_Y_MAX} ADC").pack(side=tk.LEFT)
        ttk.Label(limits, text="STM: surekli 3 fps, 8 burst, sonra ADC").pack(side=tk.LEFT, padx=(18, 0))

        ttk.Label(self.root, text="Canli ADC frame", font=("Segoe UI", 13, "bold")).pack(pady=(8, 0))
        self.canvas = tk.Canvas(self.root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT, bg="white")
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 10))
        self._draw_empty("STM frame bekleniyor")

    def _plot_bounds(self):
        width = max(self.canvas.winfo_width(), CANVAS_WIDTH)
        height = max(self.canvas.winfo_height(), CANVAS_HEIGHT)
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

    def _y(self, value, top, bottom):
        clipped = clamp(value, ADC_Y_MIN, ADC_Y_MAX)
        scale = (clipped - ADC_Y_MIN) / (ADC_Y_MAX - ADC_Y_MIN)
        return bottom - scale * (bottom - top)

    def _draw_axes(self, sample_count, sample_rate):
        self.canvas.delete("all")
        left, top, right, bottom = self._plot_bounds()
        width = max(self.canvas.winfo_width(), CANVAS_WIDTH)
        height = max(self.canvas.winfo_height(), CANVAS_HEIGHT)

        self.canvas.create_rectangle(left, top, right, bottom, outline="#333333")
        for i in range(6):
            y = top + i * (bottom - top) / 5
            value = ADC_Y_MAX - i * (ADC_Y_MAX - ADC_Y_MIN) / 5
            self.canvas.create_line(left, y, right, y, fill="#e6e6e6")
            self.canvas.create_text(left - 8, y, text=f"{value:.0f}", anchor=tk.E, fill="#333333")

        duration_us = ((sample_count - 1) / sample_rate) * 1_000_000.0 if sample_rate else 0.0
        for i in range(6):
            x = left + i * (right - left) / 5
            time_us = i * duration_us / 5
            self.canvas.create_line(x, top, x, bottom, fill="#eeeeee")
            self.canvas.create_text(x, bottom + 18, text=f"{time_us:.0f}", anchor=tk.N, fill="#333333")

        self.canvas.create_text(width / 2, height - 8, text="Time (us)", anchor=tk.S, fill="#333333")
        self.canvas.create_text(18, (top + bottom) / 2, text="ADC", angle=90, fill="#333333")
        return left, top, right, bottom

    def _draw_empty(self, text):
        self.canvas.delete("all")
        self.canvas.create_text(CANVAS_WIDTH / 2, CANVAS_HEIGHT / 2, text=text, fill="#666666")

    def _line_points(self, samples, left, top, right, bottom):
        sample_count = len(samples)
        step = max(1, sample_count // 1400)
        points = []
        for index in range(0, sample_count, step):
            points.extend((self._x(index, sample_count, left, right), self._y(samples[index], top, bottom)))
        if (sample_count - 1) % step:
            points.extend((self._x(sample_count - 1, sample_count, left, right), self._y(samples[-1], top, bottom)))
        return points

    def draw_frame(self, sequence, sample_rate, samples):
        p2p = max(samples) - min(samples)
        left, top, right, bottom = self._draw_axes(len(samples), sample_rate)
        self.canvas.create_line(
            self._line_points(samples, left, top, right, bottom),
            fill="#1f77b4",
            width=1,
        )
        self.status.set(
            f"Frame {sequence} | {sample_rate} S/s | min={min(samples)} max={max(samples)} p-p={p2p} ADC"
        )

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

    def start(self):
        if self.reader_thread and self.reader_thread.is_alive():
            return
        self.running = True
        self.reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self.reader_thread.start()
        self.status.set("Frame okunuyor...")

    def stop(self):
        self.running = False
        self.status.set("Durduruldu.")

    def _reader_loop(self):
        try:
            ser = self._open_serial()
            while self.running:
                self.messages.put(("frame",) + read_frame(ser))
        except Exception as exc:
            try:
                if self.serial_port:
                    self.serial_port.close()
            finally:
                self.serial_port = None
                self.running = False
            self.messages.put(("error", str(exc)))

    def _poll_messages(self):
        latest_frame = None
        try:
            while True:
                message = self.messages.get_nowait()
                if message[0] == "frame":
                    latest_frame = message
                elif message[0] == "error":
                    self.status.set(f"Hata: {message[1]}")
        except queue.Empty:
            pass

        if latest_frame is not None:
            _, sequence, sample_rate, samples = latest_frame
            self.draw_frame(sequence, sample_rate, samples)

        self.root.after(80, self._poll_messages)

    def close(self):
        self.running = False
        try:
            if self.serial_port:
                self.serial_port.close()
        finally:
            self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    parser = argparse.ArgumentParser(description="Live viewer for continuous STM ultrasonic frames")
    parser.add_argument("--port", help="Serial port, for example COM7")
    parser.add_argument("--baud", type=int, default=115200, help="Ignored by USB CDC, kept for compatibility")
    parser.add_argument("--list-ports", action="store_true", help="List serial ports and exit")
    args = parser.parse_args()

    if args.list_ports:
        print_serial_ports()
        return 0

    print_serial_ports()
    ContinuousViewer(args).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
