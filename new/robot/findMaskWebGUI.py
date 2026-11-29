import json
import os
import re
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
COLORS_FILE_NAME = "colors.py"

# Настройки нагрузки на кадр
MIN_CONTOUR_AREA = 40      # мусорные контуры меньше этого не считаем
MAX_CONTOURS = 40          # больше не рисуем (иначе drawContours съедает CPU)
MAX_SIGMA = 5.0            # предел размытия: sigma=10 -> ядро ~61x61 на каждый кадр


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
        try:
            presets[name] = {k: int(v) for k, v in parsed.items()}
        except (TypeError, ValueError):
            continue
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


class Params:
    """Текущие параметры маски. Словарь никогда не мутируется на месте:
    при изменении создаётся новый и подменяется целиком, поэтому поток кадров
    всегда получает согласованный снимок."""

    def __init__(self, presets, slot):
        self._lock = threading.Lock()
        self.presets = presets
        self._slot = slot
        self._col = dict(presets[slot])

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
        slot = str(slot)
        if slot not in self.presets:
            return False
        with self._lock:
            self._slot = slot
            self._col = dict(self.presets[slot])
        return True

    def save_current(self):
        with self._lock:
            self.presets[self._slot] = dict(self._col)
            return self._slot, dict(self._col)


_last_error = [0.0]


def _report_error():
    """Печатает traceback не чаще раза в 2 секунды, чтобы не залить консоль."""
    now = time.monotonic()
    if now - _last_error[0] > 2.0:
        _last_error[0] = now
        traceback.print_exc()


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

        # Площадь считается через contourArea и стоит копейки, а moments() --
        # дорого, поэтому сначала отсекаем мусор по площади.
        contours = [c for c in mask_obj.findContours() if c.getArea() >= MIN_CONTOUR_AREA]
        contours = [c for c in contours if com_min <= c.compactness() <= com_max]
        contours = [c for c in contours if nu2_min <= c.moment()['nu20'] <= nu2_max]
        contours.sort(key=lambda c: c.getArea(), reverse=True)
        contours = contours[:MAX_CONTOURS]

        return hsv, contours, mask_obj, (contours[0] if contours else None)
    except Exception:
        _report_error()
        return frame, [], None, None


def main():
    colors_path = _colors_path()
    presets = parse_colors(colors_path)
    print(f"Пресеты: {colors_path} -> {list(presets)}")

    first_slot = next(iter(presets))
    params = Params(presets, first_slot)

    cap = HardCamera(size=(820, 616))
    cap.start()

    gui = WebGUI(host='0.0.0.0', port=5000)

    KEYS = ["h_min", "h_max", "s_min", "s_max", "v_min", "v_max",
            'com_min', 'com_max', 'nu2_min', 'nu2_max', "obrez", "addH", 'blur']
    LABELS = {
        "h_min": "H Min", "h_max": "H Max",
        "s_min": "S Min", "s_max": "S Max",
        "v_min": "V Min", "v_max": "V Max",
        'com_min': "Com Min", 'com_max': "Com Max",
        'nu2_min': "nu2 Min", 'nu2_max': "nu2 Mas",
        "obrez": "Obrez", "addH": "add Hue", 'blur': 'Blur'
    }
    MAXS = {
        "h_min": 180, "h_max": 180,
        "s_min": 255, "s_max": 255,
        "v_min": 255, "v_max": 255,
        'com_min': 100, 'com_max': 100,
        'nu2_min': 100, 'nu2_max': 100,
        "obrez": 480, "addH": 180,
        "blur": 250
    }

    col = params.get()
    for key in KEYS:
        if key not in col:
            continue

        def make_cb(k):
            def cb(val):
                params.set(k, int(val))

            return cb

        gui.createTrackbar(key, "control", col[key], MAXS[key],
                           make_cb(key), label=LABELS[key])

    # ---- переключение пресета ----
    def load_slot(slot_key):
        if not params.load(slot_key):
            print(f"[preset] неизвестный пресет: {slot_key!r}")
            return
        current = params.get()
        for k in KEYS:
            if k in current:
                gui.setTrackbarPos(k, current[k])

    # ---- сохранение в активный пресет ----
    def save_slot():
        slot, current = params.save_current()
        save_colors(colors_path, presets)
        print(f"[preset {slot}] saved -> {current}")

    gui.setPresets(options={name: name for name in presets},
                   value=first_slot,
                   callback=load_slot)
    gui.onSave(save_slot)

    # ---- ArUco ----
    aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_1000)
    aruco_params = cv2.aruco.DetectorParameters()
    detector = cv2.aruco.ArucoDetector(aruco_dict, aruco_params)

    gui.start()
    print("Сервер запущен. Откройте в браузере: http://<IP-адрес>:5000")

    try:
        while gui.isRunning():
            frame = cap.get_frame()
            if frame is None:
                time.sleep(0.05)
                continue

            # Маркеры и "raw" — по исходному BGR-кадру (findObj переводит в HSV).
            corners, ids, _ = detector.detectMarkers(frame)
            if ids is not None:
                cv2.aruco.drawDetectedMarkers(frame, corners, ids)
            gui.imshow("raw", frame)

            _, contours, mask_obj, biggest = findObj(frame, params.get())

            canvas = np.zeros(frame.shape[:2], dtype=np.uint8)
            if contours:
                cv2.drawContours(canvas, [c.contour for c in contours], -1, 255, -1)
            gui.imshow("masked", canvas)

            if mask_obj is not None:
                gui.imshow("masked2", mask_obj.mask)

            if biggest is not None:
                gui.imshow("masked3", biggest.genImg(frame.shape))

            gui.waitKey(30)
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        gui.destroyAllWindows()


if __name__ == '__main__':
    main()
