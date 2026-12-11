"""Objects Wuzzy puts on the desktop. Drawn soft and shaded, like his own clips."""
from PIL import Image, ImageDraw, ImageFilter

import windows as win

SUPER = 4          # draw large, then scale down for smooth edges
FLOOR = 88 / 100   # where the folder touches the ground, as a share of its width


def vertical(size, top, bottom):
    """A top-to-bottom colour gradient."""
    w, h = size
    strip = Image.new("RGBA", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        strip.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    return strip.resize((w, h))


def draw_folder(width):
    """A manila folder with a sheet of paper, as Wuzzy carries in his clips."""
    s = width * SUPER / 100            # one unit is 1/100 of the folder width
    W, H = round(100 * s), round(96 * s)
    U = lambda *v: tuple(round(n * s) for n in v)
    image = Image.new("RGBA", (W, H))

    shadow = Image.new("L", (W, H))
    ImageDraw.Draw(shadow).ellipse(U(6, 83, 94, 94), fill=95)
    shadow = shadow.filter(ImageFilter.GaussianBlur(3 * s))
    image.paste((20, 28, 38, 255), (0, 0), shadow)

    def shape(box_or_poly, top, bottom, outline=None, radius=0):
        mask = Image.new("L", (W, H))
        d = ImageDraw.Draw(mask)
        if isinstance(box_or_poly[0], tuple):
            d.polygon(box_or_poly, fill=255)
        else:
            d.rounded_rectangle(box_or_poly, radius=round(radius * s), fill=255)
        image.paste(vertical((W, H), top, bottom), (0, 0), mask)
        if outline:
            edge = mask.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
            image.paste(outline[:3] + (255,), (0, 0), edge.point(lambda a: a * outline[3] // 255))

    # back panel with its tab
    shape(U(12, 12, 44, 30), (212, 160, 74, 255), (196, 142, 58, 255), (150, 104, 38, 120), 4)
    shape(U(9, 20, 91, 88), (214, 163, 76, 255), (190, 136, 54, 255), (150, 104, 38, 120), 5)
    # a sheet of paper peeking out
    shape([U(17, 15), U(83, 11), U(85, 52), U(19, 56)], (250, 247, 238, 255), (232, 226, 212, 255),
          (176, 168, 150, 110))
    d = ImageDraw.Draw(image)
    for y in (22, 28, 34):
        d.line(U(26, y + 1, 72, y - 2), fill=(190, 196, 208, 255), width=max(1, round(1.4 * s)))
    # front panel, slightly tilted towards the viewer
    shape([U(7, 36), U(93, 36), U(89, 88), U(11, 88)], (245, 212, 132, 255), (226, 178, 92, 255),
          (160, 112, 42, 140))
    d.line(U(9, 37.5, 91, 37.5), fill=(252, 232, 176, 255), width=max(1, round(1.6 * s)))
    return image.resize((W // SUPER, H // SUPER), Image.Resampling.LANCZOS)


def canvas(width, height_units):
    """A supersampled canvas with a soft floor shadow and a shape painter."""
    s = width * SUPER / 100
    W, H = round(100 * s), round(height_units * s)
    U = lambda *v: tuple(round(n * s) for n in v)
    image = Image.new("RGBA", (W, H))
    shadow = Image.new("L", (W, H))
    floor = height_units - 8
    ImageDraw.Draw(shadow).ellipse(U(8, floor - 5, 92, floor + 6), fill=90)
    image.paste((20, 28, 38, 255), (0, 0), shadow.filter(ImageFilter.GaussianBlur(3 * s)))

    def shape(box_or_poly, top, bottom, outline=None, radius=0, ellipse=False):
        mask = Image.new("L", (W, H))
        d = ImageDraw.Draw(mask)
        if isinstance(box_or_poly[0], tuple):
            d.polygon(box_or_poly, fill=255)
        elif ellipse:
            d.ellipse(box_or_poly, fill=255)
        else:
            d.rounded_rectangle(box_or_poly, radius=round(radius * s), fill=255)
        image.paste(vertical((W, H), top, bottom), (0, 0), mask)
        if outline:
            edge = mask.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
            image.paste(outline[:3] + (255,), (0, 0), edge.point(lambda a: a * outline[3] // 255))
    return image, U, shape, s


def finish(image):
    return image.resize((image.width // SUPER, image.height // SUPER), Image.Resampling.LANCZOS)


def draw_cushion(width):
    """A plump cushion to sit on."""
    image, U, shape, s = canvas(width, 62)
    shape(U(6, 22, 94, 56), (232, 122, 110, 255), (190, 84, 78, 255), (130, 52, 48, 140), 16)
    shape(U(14, 25, 86, 33), (246, 164, 150, 255), (232, 128, 116, 255), radius=4)
    d = ImageDraw.Draw(image)
    d.ellipse(U(46, 36, 54, 44), fill=(150, 62, 58, 255))
    return finish(image)


def draw_lamp(width):
    """A little reading lamp with a warm glow."""
    image, U, shape, s = canvas(width, 150)
    glow = Image.new("L", image.size)
    ImageDraw.Draw(glow).ellipse(U(10, 10, 90, 80), fill=70)
    image.paste((255, 214, 120, 255), (0, 0), glow.filter(ImageFilter.GaussianBlur(10 * s)))
    shape(U(47, 50, 53, 132), (120, 110, 100, 255), (80, 72, 66, 255))
    shape(U(28, 128, 72, 142), (110, 100, 92, 255), (70, 62, 56, 255), (40, 36, 32, 140), 5)
    shape([U(30, 22), U(70, 22), U(82, 56), U(18, 56)], (255, 226, 150, 255), (236, 176, 84, 255),
          (160, 110, 40, 150))
    return finish(image)


def draw_plant(width):
    """A potted plant: his sprout's big cousin."""
    image, U, shape, s = canvas(width, 130)
    d = ImageDraw.Draw(image)
    for points, colour in ((((50, 86), (22, 40), (38, 30)), (92, 168, 88, 255)),
                           (((50, 86), (78, 36), (62, 26)), (110, 186, 96, 255)),
                           (((50, 86), (46, 18), (58, 20)), (126, 200, 104, 255))):
        d.polygon([U(*p) for p in points], fill=colour)
    shape([U(24, 80), U(76, 80), U(68, 122), U(32, 122)], (204, 120, 80, 255), (160, 86, 56, 255),
          (110, 58, 36, 150))
    shape(U(20, 76, 80, 88), (220, 138, 96, 255), (190, 110, 72, 255), radius=3)
    return finish(image)


DRAWERS = {"folder": draw_folder, "kussen": draw_cushion, "lampje": draw_lamp, "plantje": draw_plant}
FLOORS = {"folder": FLOOR, "kussen": 54 / 100, "lampje": 142 / 100, "plantje": 122 / 100}


class DesktopProp:
    def __init__(self, kind, x, y, expires, surface=None, visible=True, desktop=True, width=60):
        self.kind, self.x, self.y, self.expires = kind, x, y, expires
        self.surface = surface
        image = DRAWERS.get(kind, draw_folder)(max(24, round(width)))
        self.size = image.size
        self.floor = round(FLOORS.get(kind, FLOOR) * image.width)
        self.overlay = win.Overlay(*self.size) if desktop else None
        self.pixels = image.convert("RGBa").tobytes("raw", "BGRa")
        self.drawn = None
        self.show(visible)

    def show(self, visible):
        origin = (round(self.x) - self.size[0] // 2, round(self.y) - self.floor)
        if self.overlay and visible and origin != self.drawn:
            self.overlay.draw(*origin, self.pixels)
            if self.drawn is None:
                self.overlay.reveal()
            self.drawn = origin
        elif self.overlay and not visible and self.drawn is not None:
            self.overlay.hide()
            self.drawn = None

    def close(self):
        if self.overlay:
            self.overlay.close()
