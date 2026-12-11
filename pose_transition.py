import cv2
import numpy as np
from PIL import Image


class PoseTransition:
    """Warp both silhouettes toward the same pose before mixing their pixels."""

    def __init__(self, source, target, *, ground=None):
        self.source = source
        self.target = target
        w, h = source.size
        self.first = np.asarray(source.convert("RGBa"))
        self.last = np.asarray(target.convert("RGBa"))
        self.grid_x, self.grid_y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        self.w, self.h = w, h
        first = self.features(self.first)
        last = self.features(self.last)
        self.forward = self.flow(first, last)
        self.backward = self.flow(last, first)
        if ground is not None:
            # The pose can bend above the soles. Keep its contact with the
            # desktop fixed as the two frames move into one another.
            vertical = np.clip((ground - self.grid_y) / 17, 0, 1)
            self.forward[:, :, 1] *= vertical
            self.backward[:, :, 1] *= vertical

    @staticmethod
    def features(image):
        # A visible outline matters here even when the fur is dark.
        gray = cv2.cvtColor(image, cv2.COLOR_RGBA2GRAY)
        gray = cv2.addWeighted(gray, .70, image[:, :, 3], .30, 0)
        return cv2.resize(gray, (80, 88), interpolation=cv2.INTER_AREA)

    def flow(self, before, after):
        flow = cv2.calcOpticalFlowFarneback(before, after, None, .5, 3, 21, 4, 5, 1.2, 0)
        flow = cv2.resize(flow, (self.w, self.h), interpolation=cv2.INTER_LINEAR)
        flow *= (self.w / before.shape[1], self.h / before.shape[0])
        return np.clip(flow, -60, 60)

    def warp(self, pixels, flow, progress):
        return cv2.remap(pixels, self.grid_x-flow[:, :, 0]*progress,
                         self.grid_y-flow[:, :, 1]*progress, cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT)

    def frame(self, progress):
        progress = float(progress)
        if progress <= 0:
            return self.source
        if progress >= 1:
            return self.target
        pixels = cv2.addWeighted(self.warp(self.first, self.forward, progress), 1-progress,
                                 self.warp(self.last, self.backward, 1-progress), progress, 0)
        return Image.frombytes("RGBa", self.source.size, pixels.tobytes()).convert("RGBA")
