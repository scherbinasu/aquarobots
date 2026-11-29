import cv2
try:
    from cv2 import cv2
except ImportError:
    pass
import numpy as np
from myClassMathObj import *

COLOR_SPACE_RGB = cv2.COLOR_RGB2HSV
COLOR_SPACE_BGR = cv2.COLOR_BGR2HSV
COLOR_SPACE_HSV = -1#cv2.COLOR_HSV2HSV

# Абсолютный "пол" площади контура: всё, что меньше, — шум из пары пикселей.
# mask_area_bounds() не опускается ниже него, даже если маска крошечная.
MIN_CONTOUR_AREA = 40


def mask_area_bounds(mask_px, area_min_percent, area_max_percent):
    """Границы площади контура в пикселях, посчитанные по самой маске.

    Пороги заданы в процентах от числа пикселей маски (mask_px), поэтому при
    подборе HSV-порогов границы подстраиваются вместе с маской: маска выросла
    вдвое — границы тоже. Одинаковые проценты дают разные пиксели на разном
    расстоянии/освещении, и отсекать мусор вручную каждый раз не нужно.

    Возвращает (min_area, max_area) в пикселях.
    area_max_percent <= 0 означает "без верхнего предела" (max_area = inf);
    контур физически не может быть больше маски, так что 100 % — это уже
    фактически отсутствие верхнего фильтра.
    """
    mask_px = max(0, int(mask_px))
    try:
        low_pct = min(100.0, max(0.0, float(area_min_percent)))
    except (TypeError, ValueError):
        low_pct = 0.0
    try:
        high_pct = min(100.0, max(0.0, float(area_max_percent)))
    except (TypeError, ValueError):
        high_pct = 100.0

    min_area = mask_px * low_pct / 100.0
    if min_area < MIN_CONTOUR_AREA:
        min_area = float(MIN_CONTOUR_AREA)

    if high_pct <= 0 or mask_px <= 0:
        return min_area, float("inf")

    max_area = mask_px * high_pct / 100.0
    if max_area < min_area:
        max_area = min_area
    return min_area, max_area



class FindFrame:
    __center = None
    __colorSpace = None

    def __init__(self, frame, colorSpace):
        self.__colorSpace = colorSpace
        if colorSpace == COLOR_SPACE_HSV:
            self.frame = frame
        else:
            self.frame = cv2.cvtColor(frame, colorSpace)


    def normalize(self):
        self.frame = cv2.normalize(self.frame, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX)
        return

    def HSV2Gray(self, Hk, Sk, Vk):
        img = self.frame
        h = img[:, :, 0].astype(np.float32)
        s = img[:, :, 1].astype(np.float32)
        v = img[:, :, 2].astype(np.float32)
        gray_float = (h * Hk) / 3 + (s * Sk) / 3 + (v * Vk) / 3
        gray = np.clip(gray_float, 0, 255).astype(np.uint8)
        self.frame = gray
        return gray

    def getCenter(self):
        if self.__center is None:
            self.__center = Point(tuple(map(lambda x: x / 2, self.frame.shape[1::-1])))
        return self.__center

    def cropping(self, fromX, toX, fromY, toY):
        self.frame = self.frame[fromY:toY, fromX:toX]
        self.__center = None

    def inRangeF(self, color=None):
        """Возвращает бинарную маску для заданного цвета."""
        try:
            img = self.frame
            lower = (int(color['h_min']), int(color['s_min']), int(color['v_min']))
            upper = (int(color['h_max']), int(color['s_max']), int(color['v_max']))
            masked = cv2.inRange(cv2.cvtColor(img, self.__colorSpace), lower, upper)
            # Обрезка верхней части
            obrez = int(color['obrez'])
            if obrez > 0:
                masked[:obrez, :] = 0
            return FindMask(masked)
        except Exception:
            # Раньше здесь был сломанный код (getCenter) + NameError внутри except.
            shape = self.frame.shape[:2] if getattr(self, 'frame', None) is not None else (1, 1)
            return FindMask(np.zeros(shape, np.uint8))


class FindMask:
    __center = None
    __moment = None

    def __init__(self, mask):
        self.mask = mask

    def getCenter(self):
        if self.__center is None or self.__moment is None:
            self.__moment = cv2.moments(self.mask)
            if self.__moment['m00'] > 0:
                self.__center = Point((self.__moment["m10"] / self.__moment["m00"], self.__moment["m01"] / self.__moment["m00"]))
            else:
                self.__center = 0
        return self.__center


    def findContours(self, mode=cv2.RETR_LIST, method=cv2.CHAIN_APPROX_SIMPLE):
        # CHAIN_APPROX_SIMPLE вместо CHAIN_APPROX_NONE: точек границы в разы
        # меньше, а arcLength()/moments() по ним заметно дешевле.
        contours = cv2.findContours(self.mask, mode, method)[0]
        return [FindContour(c) for c in contours]


class FindContour:
    __compactness = None
    __center = None
    __area = None
    __arcLength = None
    __Orientation = None
    __moment = None

    def __init__(self, contour):
        self.contour = contour

    def __remove_param(self):
        self.__compactness = None
        self.__center = None
        self.__area = None
        self.__arcLength = None
        self.__Orientation = None
        self.__moment = None

    # ========== Генератор ==========#
    def genImg(self, size):
        h, w = size[:2]
        bw = np.zeros((h, w), dtype=np.uint8)
        return cv2.drawContours(bw, [self.contour], -1, 255, -1)
    # ========== Преобразования ==========#
    def approx(self, k=0.02):
        perimeter = cv2.arcLength(self.contour, True)
        epsilon = perimeter * k
        self.contour = cv2.approxPolyDP(self.contour, epsilon, True)
        self.__remove_param()

    # ========== Параметры ==========#
    def compactness(self):
        if self.__compactness is None:
            area = self.getArea()
            perimeter = cv2.arcLength(self.contour, True)
            if perimeter == 0 or area == 0:
                self.__compactness = 0
            else:
                self.__compactness = (4 * math.pi * area) / (perimeter * perimeter)
        return self.__compactness

    def getCenter(self):
        if self.__center is None or self.__moment is None:
            self.__moment = cv2.moments(self.contour)
            if self.__moment['m00'] > 0:
                self.__center = Point((self.__moment["m10"] / self.__moment["m00"], self.__moment["m01"] / self.__moment["m00"]))
            else:
                self.__center = 0
        return self.__center
    def moment(self):
        if self.__moment is None:
            self.__moment = cv2.moments(self.contour)
        return self.__moment

    def getArea(self):
        if self.__area is None:
            self.__area = cv2.contourArea(self.contour)
        return self.__area

    def arcLength(self):
        if self.__arcLength is None:
            self.__arcLength = cv2.arcLength(self.contour, True)
        return self.__arcLength

    def getOrientation(self):
        """Возвращает угол ориентации контура (в градусах, от 0 до 180)"""
        if self.__Orientation is None:
            pts = self.contour
            sz = len(pts)
            data_pts = np.empty((sz, 2), dtype=np.float64)
            for i in range(data_pts.shape[0]):
                data_pts[i, 0] = pts[i, 0, 0]
                data_pts[i, 1] = pts[i, 0, 1]
            mean = np.empty((0))
            mean, eigenvectors, _ = cv2.PCACompute2(data_pts, mean)
            vx, vy = eigenvectors[0]
            angle_rad = math.atan2(vy, vx)
            self.__Orientation = Direction(angle_rad)
        return self.__Orientation
