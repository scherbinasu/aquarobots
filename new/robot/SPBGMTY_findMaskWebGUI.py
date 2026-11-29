"""Веб-настройка цветовых масок (SPBGMY).

Примеры запуска:
    python3 SPBGMY_findMaskWebGUI.py
        один порт 5000, пресет первый из файла (как раньше)

    python3 SPBGMY_findMaskWebGUI.py --ports 5000,5001,5002
        три независимых интерфейса: 5000 -> Red, 5001 -> Green, 5002 -> Yellow
        (пресеты берутся по порядку из SPBGMY_colors.py)

    python3 SPBGMY_findMaskWebGUI.py --ports 5000 5001 --slots Red,Green
        привязка портов к пресетам вручную

    python3 SPBGMY_findMaskWebGUI.py --ports 5000-5002 --raw all
        диапазон портов и исходный кадр на каждом порту

Каждый порт — отдельный веб-интерфейс со своими ползунками и своим активным
пресетом маски. Камера одна: кадр захватывается один раз за итерацию и
раздаётся всем портам, а маска для каждого порта считается по его
собственным параметрам. Кнопка "Сохранить" пишет активный пресет порта в
файл SPBGMY_colors.py, поэтому разные вкладки могут настраивать разные маски
одновременно.

Пороги площади контура (Area Min % / Area Max %) заданы в процентах от
числа пикселей маски и пересчитываются на каждом кадре: маска растёт или
сжимается — границы едут вместе с ней. На кадре "masked" пишется
mask=<px> и получившийся диапазон area=<min>..<max>px, а также площади трёх
крупнейших контуров — по ним и подбираются ползунки.
"""

import argparse
import json
import os
import re
import sys
import threading
import time
import traceback
from pathlib import Path

import cv2
import numpy as np

from control.camera.camera_shared import HardCamera
from control.web.webGUI import WebGUI

import findOpenCV


# ---------------------------------------------------------------------------
# Файл пресетов (маски). Раньше путь был зашит как
# /home/ubuntu/aquarobots/new/colors.py; теперь ищется рядом со скриптом,
# чтобы скрипт работал и в репозитории, и на роботе.
# ---------------------------------------------------------------------------
COLORS_FILE_NAME = "SPBGMTY_colors.py"

# Настройки нагрузки на кадр
# Абсолютный "пол" площади контура живёт в findOpenCV.MIN_CONTOUR_AREA;
# сами пороги площади считаются от площади маски (ползунки Area Min/Max %).
MAX_CONTOURS = 40          # больше не рисуем (иначе drawContours съедает CPU)
MAX_SIGMA = 5.0            # предел размытия: sigma=10 -> ядро ~61x61 на каждый кадр

DEFAULT_PORT = 5000
DEFAULT_JPEG_QUALITY = 70
DEFAULT_STREAM_FPS = 12
DEFAULT_MAX_CLIENTS = 16

# Параметры маски. Порядок важен: в этом же порядке они идут в интерфейсе.
KEYS = ["h_min", "h_max", "s_min", "s_max", "v_min", "v_max",
        'com_min', 'com_max', 'nu2_min', 'nu2_max', "obrez", "addH", 'blur',
        'area_min', 'area_max']

LABELS = {
    "h_min": "H Min", "h_max": "H Max",
    "s_min": "S Min", "s_max": "S Max",
    "v_min": "V Min", "v_max": "V Max",
    'com_min': "Com Min", 'com_max': "Com Max",
    'nu2_min': "nu2 Min", 'nu2_max': "nu2 Mas",
    "obrez": "Obrez", "addH": "add Hue", 'blur': 'Blur',
    'area_min': "Area Min %", 'area_max': "Area Max %"
}

MAXS = {
    "h_min": 180, "h_max": 180,
    "s_min": 255, "s_max": 255,
    "v_min": 255, "v_max": 255,
    'com_min': 100, 'com_max': 100,
    'nu2_min': 100, 'nu2_max': 100,
    "obrez": 480, "addH": 180,
    "blur": 250,
    "area_min": 100, "area_max": 100
}

# Если в файле пресета не хватает ключа — подставляем разумный дефолт,
# чтобы findObj() никогда не падал на KeyError.
DEFAULTS = {
    "h_min": 0, "h_max": 180,
    "s_min": 0, "s_max": 255,
    "v_min": 0, "v_max": 255,
    'com_min': 0, 'com_max': 100,
    'nu2_min': 0, 'nu2_max': 100,
    "obrez": 0, "addH": 0,
    "blur": 0,
    # Пороги площади контура — в процентах от площади маски, см. findObj()
    "area_min": 0, "area_max": 100
}


def _colors_path():
    """Ищет файл пресетов: env -> new/colors.py -> robot/control/colors.py -> /home/ubuntu/..."""
    env = os.environ.get("MASK_COLORS_FILE")
    if env:
        return Path(env)
    here = Path(__file__).resolve().parent
    candidates = [
        here.parent / COLORS_FILE_NAME,              # new/colors.py (его импортирует main.py)
        here / "control" / COLORS_FILE_NAME,         # new/robot/control/colors.py
        here / COLORS_FILE_NAME,
        Path("/home/ubuntu/aquarobots/new") / COLORS_FILE_NAME,
    ]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        "Не найден файл пресетов. Искал: " + ", ".join(str(p) for p in candidates))


_ASSIGN_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*(\{.*\})\s*$")


def _normalize(col):
    """Приводит словарь пресета к полному набору KEYS (int + обрезка по MAXS)."""
    out = {}
    for key in KEYS:
        try:
            value = int(col.get(key, DEFAULTS[key]))
        except (TypeError, ValueError):
            value = DEFAULTS[key]
        out[key] = max(0, min(MAXS[key], value))
    return out


def parse_colors(path):
    """Читает `Name = {..}` строки и возвращает {name: {param: int}} в порядке файла."""
    presets = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _ASSIGN_RE.match(line)
        if not match:
            continue
        name, body = match.group(1), match.group(2)
        try:
            parsed = json.loads(body.replace("'", '"'))
        except json.JSONDecodeError:
            continue
        if not isinstance(parsed, dict):
            continue
        presets[name] = _normalize(parsed)
    if not presets:
        raise ValueError(f"В {path} не найдено ни одного пресета вида `Name = {{...}}`")
    return presets


def save_colors(path, presets):
    """Атомарная запись пресетов (временный файл + os.replace)."""
    lines = [""]
    for name, params in presets.items():
        lines.append(f"{name} = {dict(params)}")
    data = "\n".join(lines) + "\n"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, path)


class PresetStore:
    """Общий для всех портов набор масок + запись в файл.

    Порт меняет только свой активный пресет, но файл общий, поэтому запись
    сериализуется одним замком и делается атомарно. Подписчики получают
    уведомление, когда какой-то порт сохранил пресет, — так остальные порты,
    открытые на том же пресете, подхватывают новые значения.
    """

    def __init__(self, path, presets):
        self.path = path
        self._lock = threading.Lock()
        self._presets = {name: _normalize(params) for name, params in presets.items()}
        self._subscribers = []

    def names(self):
        with self._lock:
            return list(self._presets)

    def get(self, slot):
        with self._lock:
            col = self._presets.get(slot)
            return None if col is None else dict(col)

    def put(self, slot, col, source=None):
        col = _normalize(col)
        with self._lock:
            self._presets[slot] = col
            save_colors(self.path, self._presets)
            subscribers = list(self._subscribers)
        for callback in subscribers:
            try:
                callback(slot, source)
            except Exception:
                traceback.print_exc()
        return col

    def subscribe(self, callback):
        with self._lock:
            self._subscribers.append(callback)


class Params:
    """Параметры маски одного порта. Словарь никогда не мутируется на месте:
    при изменении создаётся новый и подменяется целиком, поэтому поток кадров
    всегда получает согласованный снимок."""

    def __init__(self, store, slot):
        self._lock = threading.Lock()
        self._store = store
        self._slot = slot
        self._col = store.get(slot) or {}

    def get(self):
        with self._lock:
            return self._col

    def slot(self):
        with self._lock:
            return self._slot

    def set(self, key, value):
        with self._lock:
            col = dict(self._col)
            col[key] = value
            self._col = col

    def load(self, slot):
        col = self._store.get(slot)
        if col is None:
            return False
        with self._lock:
            self._slot = slot
            self._col = col
        return True

    def snapshot(self):
        with self._lock:
            return self._slot, dict(self._col)

    def refresh(self, slot):
        """Другой порт сохранил наш пресет — подхватываем новые значения."""
        col = self._store.get(slot)
        if col is None:
            return False
        with self._lock:
            if self._slot != slot:
                return False
            self._col = col
        return True


_last_error = [0.0]


def _report_error():
    """Печатает traceback не чаще раза в 2 секунды, чтобы не залить консоль."""
    now = time.monotonic()
    if now - _last_error[0] > 2.0:
        _last_error[0] = now
        traceback.print_exc()


def _contour_center(c):
    """Центр контура или None: у вырожденного контура getCenter() вернёт 0."""
    try:
        center = c.getCenter()
    except Exception:
        return None
    if isinstance(center, int):
        return None
    return center


def findObj(frame, paramsObj):
    """Возвращает (hsv, contours, FindMask, лучший FindContour).

    При ошибке возвращает 4 значения, чтобы распаковка в main() не падала.
    """
    try:
        lower = (int(paramsObj['h_min']), int(paramsObj['s_min']), int(paramsObj['v_min']))
        upper = (int(paramsObj['h_max']), int(paramsObj['s_max']), int(paramsObj['v_max']))

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # uint8-переполнение: 100 + 180 = 280 -> 24, а нужно 280 % 180 = 100.
        add_h = int(paramsObj['addH'])
        if add_h:
            hsv[:, :, 0] = (hsv[:, :, 0].astype(np.int16) + add_h) % 180

        sigma = float(paramsObj['blur']) / 50.0
        sigma = min(max(sigma, 0.0), MAX_SIGMA)
        if sigma >= 0.3:
            hsv = cv2.GaussianBlur(hsv, (0, 0), sigmaX=sigma, sigmaY=sigma)

        masked = cv2.inRange(hsv, lower, upper)
        obrez = int(paramsObj['obrez'])
        if obrez > 0:
            masked[:obrez, :] = 0

        mask_obj = findOpenCV.FindMask(masked)
        com_min = float(paramsObj['com_min']) / 100.0
        com_max = float(paramsObj['com_max']) / 100.0
        nu2_min = float(paramsObj['nu2_min']) / 100.0
        nu2_max = float(paramsObj['nu2_max']) / 100.0

        # Площадь маски — база для порогов площади контуров: они заданы в
        # процентах от неё (ползунки Area Min/Max %), поэтому подстраиваются
        # под маску сами. Сначала отсекаем по площади (contourArea стоит
        # копейки), и только потом считаем дорогие moments().
        mask_px = cv2.countNonZero(masked)
        min_area, max_area = findOpenCV.mask_area_bounds(
            mask_px,
            paramsObj.get('area_min', DEFAULTS['area_min']),
            paramsObj.get('area_max', DEFAULTS['area_max']))
        contours = [c for c in mask_obj.findContours()
                    if min_area <= c.getArea() <= max_area]
        contours = [c for c in contours if com_min <= c.compactness() <= com_max]
        contours = [c for c in contours if nu2_min <= c.moment()['nu20'] <= nu2_max]
        contours.sort(key=lambda c: c.getArea(), reverse=True)
        contours = contours[:MAX_CONTOURS]

        return hsv, contours, mask_obj, (contours[0] if contours else None)
    except Exception:
        _report_error()
        return frame, [], None, None


class MaskPort:
    """Один веб-порт = одна независимая настройка маски.

    Свои ползунки, свой выбор пресета, своя кнопка "Сохранить". Кадр и его
    маска в другие порты не утекают: compute идёт по params этого порта.
    """

    def __init__(self, store, slot, port, host="0.0.0.0", publish_raw=False,
                 jpeg_quality=DEFAULT_JPEG_QUALITY, stream_fps=DEFAULT_STREAM_FPS,
                 max_clients=DEFAULT_MAX_CLIENTS):
        self.store = store
        self.port = int(port)
        self.slot = slot
        self.publish_raw = publish_raw
        self.params = Params(store, slot)
        self.gui = WebGUI(
            host=host, port=self.port,
            jpeg_quality=jpeg_quality, stream_fps=stream_fps,
            max_clients=max_clients,
            # Заголовок вкладки: по нему видно, какой порт/пресет открыт.
            title=f"{self.port} · {slot}",
        )
        self._setup_controls()
        store.subscribe(self._on_store_change)

    # ---------- интерфейс ----------
    def _setup_controls(self):
        gui = self.gui
        col = self.params.get()
        for key in KEYS:
            gui.createTrackbar(key, "control", col.get(key, DEFAULTS[key]),
                               MAXS[key], self._make_callback(key), label=LABELS[key])

        gui.setPresets(options={name: name for name in self.store.names()},
                       value=self.slot,
                       callback=self.load_slot)
        gui.onSave(self.save_slot)

    def _make_callback(self, key):
        def cb(value):
            self.params.set(key, int(value))

        return cb

    def _push_trackbars(self):
        col = self.params.get()
        for key in KEYS:
            self.gui.setTrackbarPos(key, col.get(key, DEFAULTS[key]))

    def load_slot(self, slot):
        """Пользователь выбрал другой пресет в этом порту."""
        if not self.params.load(slot):
            print(f"[{self.port}] неизвестный пресет: {slot!r}")
            self.gui.setPresetValue(self.slot)
            return
        self.slot = slot
        self._push_trackbars()
        print(f"[{self.port}] пресет -> {slot}")

    def save_slot(self):
        """Кнопка "Сохранить": текущие ползунки этого порта -> его пресет."""
        slot, col = self.params.snapshot()
        self.store.put(slot, col, source=self)
        print(f"[{self.port} | {slot}] сохранено -> {col}")

    def _on_store_change(self, slot, source=None):
        """Кто-то сохранил пресет. Если это наш пресет и не мы — обновляемся."""
        if source is self:
            return
        if self.params.refresh(slot):
            self._push_trackbars()
            print(f"[{self.port}] пресет {slot} обновлён другим портом")

    # ---------- кадры ----------
    def process(self, frame):
        if not self.gui.isRunning():
            return
        if self.publish_raw:
            self.gui.imshow("raw", frame)

        col = self.params.get()
        _, contours, mask_obj, biggest = findObj(frame, col)

        canvas = np.zeros(frame.shape[:2], dtype=np.uint8)
        if contours:
            cv2.drawContours(canvas, [c.contour for c in contours], -1, 255, -1)

        # Подписываем кадр: сколько пикселей в маске, какие границы площади из
        # этого получились и площади крупнейших контуров. Так видно, что именно
        # отсекают ползунки Area Min/Max %.
        if mask_obj is not None:
            mask_px = int(cv2.countNonZero(mask_obj.mask))
            min_area, max_area = findOpenCV.mask_area_bounds(
                mask_px, col.get('area_min', DEFAULTS['area_min']),
                col.get('area_max', DEFAULTS['area_max']))
            max_txt = "inf" if max_area == float("inf") else f"{max_area:.0f}"
            cv2.putText(canvas,
                        f"mask={mask_px}px  area {min_area:.0f}..{max_txt}px",
                        (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, 255, 1, cv2.LINE_AA)
            for c in contours[:3]:
                center = _contour_center(c)
                if center is None:
                    continue
                x, y = center.to_int()
                cv2.putText(canvas, f"A={c.getArea():.0f}", (x + 4, y),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, 255, 1, cv2.LINE_AA)

        self.gui.imshow("masked", canvas)

        if mask_obj is not None:
            self.gui.imshow("masked2", mask_obj.mask)

        if biggest is not None:
            self.gui.imshow("masked3", biggest.genImg(frame.shape))

    # ---------- жизненный цикл ----------
    def start(self):
        self.gui.start()

    def stop(self):
        self.gui.destroyAllWindows()


def parse_ports(values):
    """'5000,5001 5002' / ['5000,5001'] / '5000-5002' -> [5000, 5001, 5002]."""
    ports = []
    for chunk in values:
        for part in re.split(r"[,;\s]+", str(chunk).strip()):
            if not part:
                continue
            if "-" in part[1:]:
                start_s, end_s = part.split("-", 1)
                try:
                    start, end = int(start_s), int(end_s)
                except ValueError:
                    raise SystemExit(f"--ports: не понял диапазон {part!r}")
                if end < start:
                    raise SystemExit(f"--ports: диапазон {part!r} задан наоборот")
                numbers = range(start, end + 1)
            else:
                try:
                    numbers = [int(part)]
                except ValueError:
                    raise SystemExit(f"--ports: не число {part!r}")
            for port in numbers:
                if not 1 <= port <= 65535:
                    raise SystemExit(f"--ports: некорректный порт {port}")
                if port not in ports:
                    ports.append(port)
    if not ports:
        raise SystemExit("--ports: не указано ни одного порта")
    return ports


def assign_slots(ports, names, requested=None):
    """Какой пресет отдать какому порту.

    Без --slots: первые пресеты файла по порядку (если портов больше, чем
    пресетов, — по кругу). С --slots: ровно по списку.
    """
    if requested:
        slots = [part.strip()
                 for chunk in requested
                 for part in re.split(r"[,;\s]+", str(chunk).strip())
                 if part.strip()]
        if len(slots) == 1:
            slots = slots * len(ports)
        if len(slots) != len(ports):
            raise SystemExit(
                f"--slots: указано {len(slots)} пресетов на {len(ports)} портов")
    else:
        slots = [names[i % len(names)] for i in range(len(ports))]

    unknown = [slot for slot in slots if slot not in names]
    if unknown:
        raise SystemExit(
            "Неизвестные пресеты: " + ", ".join(unknown) +
            ". Есть: " + ", ".join(names))
    return slots


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Настройка цветовых масок через веб. Один порт = одна маска.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Примеры:\n"
            "  python3 SPBGMY_findMaskWebGUI.py --ports 5000,5001,5002\n"
            "  python3 SPBGMY_findMaskWebGUI.py --ports 5000-5002 --raw all\n"
            "  python3 SPBGMY_findMaskWebGUI.py --ports 5000,5001 --slots Red,Green\n"
        ),
    )
    parser.add_argument(
        "--ports", nargs="+", default=[str(DEFAULT_PORT)], metavar="PORT",
        help="порты через запятую/пробел или диапазоном 5000-5002 "
             "(по умолчанию %(default)s)")
    parser.add_argument(
        "--slots", nargs="+", default=None, metavar="NAME",
        help="пресеты для портов по порядку; по умолчанию первые из файла")
    parser.add_argument(
        "--host", default="0.0.0.0",
        help="адрес привязки (по умолчанию %(default)s)")
    parser.add_argument(
        "--raw", choices=("first", "all", "none"), default="first",
        help="на каких портах отдавать исходный кадр 'raw': только на первом, "
             "на всех или нигде (по умолчанию %(default)s; 'all' заметно "
             "нагружает CPU на Raspberry Pi)")
    parser.add_argument(
        "--colors", default=None, metavar="PATH",
        help="файл пресетов (по умолчанию ищется автоматически)")
    parser.add_argument(
        "--jpeg-quality", type=int, default=DEFAULT_JPEG_QUALITY,
        help="качество JPEG (по умолчанию %(default)s)")
    parser.add_argument(
        "--fps", type=int, default=DEFAULT_STREAM_FPS,
        help="кадров в секунду на видеопоток (по умолчанию %(default)s)")
    parser.add_argument(
        "--max-clients", type=int, default=DEFAULT_MAX_CLIENTS,
        help="сколько MJPEG-потоков обслуживает один порт (по умолчанию "
             "%(default)s)")
    parser.add_argument(
        "--list-slots", action="store_true",
        help="показать пресеты из файла и выйти")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    colors_path = Path(args.colors) if args.colors else _colors_path()
    presets = parse_colors(colors_path)
    names = list(presets)
    print(f"Пресеты: {colors_path} -> {names}")

    if args.list_slots:
        for name, col in presets.items():
            print(f"  {name}: {col}")
        return 0

    ports = parse_ports(args.ports)
    slots = assign_slots(ports, names, args.slots)
    store = PresetStore(colors_path, presets)

    print("Раскладка портов:")
    used = {}
    for port, slot in zip(ports, slots):
        print(f"  {port} -> {slot}")
        if slot in used:
            print(f"  ! пресет {slot} назначен и на {used[slot]}, и на {port}: "
                  f"сохранение из одного перезапишет другой")
        used[slot] = port

    try:
        cap = HardCamera(size=(820, 616))
        cap.start()
    except Exception:
        traceback.print_exc()
        print("Не удалось открыть камеру (picamera2 / подключение).")
        return 1

    workers = []
    raw_assigned = False
    try:
        for port, slot in zip(ports, slots):
            # raw на всех портах = args.raw == "all"; иначе отдадим его первому
            # успешно запустившемуся порту (см. ниже).
            worker = MaskPort(
                store, slot, port,
                host=args.host,
                publish_raw=(args.raw == "all"),
                jpeg_quality=args.jpeg_quality,
                stream_fps=args.fps,
                max_clients=args.max_clients,
            )
            try:
                worker.start()
            except Exception as exc:
                print(f"[{port}] не удалось запустить сервер: {exc}")
                worker.stop()
                continue
            if args.raw == "first" and not raw_assigned:
                worker.publish_raw = True
                raw_assigned = True
            workers.append(worker)
    except Exception:
        traceback.print_exc()

    if not workers:
        cap.release()
        print("Ни один порт не запустился.")
        return 1

    print("Открывайте в браузере:")
    for worker in workers:
        raw_note = "" if worker.publish_raw else "  (без raw)"
        print(f"  http://<IP-адрес>:{worker.port}  -> пресет {worker.slot}{raw_note}")
    if args.raw == "first" and len(workers) > 1:
        print("Подсказка: raw-кадр только на первом порту; "
              "--raw all — на всех, --raw none — нигде.")
    print("Ctrl+C — остановить.")

    # ---- ArUco ----
    aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_1000)
    aruco_params = cv2.aruco.DetectorParameters()
    detector = cv2.aruco.ArucoDetector(aruco_dict, aruco_params)

    try:
        while any(worker.gui.isRunning() for worker in workers):
            frame = cap.get_frame()
            if frame is None:
                time.sleep(0.05)
                continue

            # Маркеры и "raw" — по исходному BGR-кадру (findObj переводит в HSV).
            corners, ids, _ = detector.detectMarkers(frame)
            if ids is not None:
                cv2.aruco.drawDetectedMarkers(frame, corners, ids)

            # Один кадр камеры -> маска каждого порта по его параметрам.
            for worker in workers:
                worker.process(frame)

            time.sleep(0.03)
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        for worker in workers:
            worker.stop()
        print("Остановлено.")
    return 0


if __name__ == '__main__':
    sys.exit(main())
