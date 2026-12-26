"""Read-only SDL_ttf sizes and glyph masks for the stock Windows Chinese fonts."""
import ctypes as ct
import os
from pathlib import Path


FACES = {
    "serif_bold": "NotoSerifCJKsc-Bold.otf",
    "serif": "NotoSerifCJKsc-Regular.otf",
    "sans_bold": "NotoSansCJKsc-Bold.otf",
    "sans": "NotoSansCJKsc-Regular.otf",
}
_INDEX8 = 0x13000801
_LIGHT = 1


class _Color(ct.Structure):
    _fields_ = [("r", ct.c_uint8), ("g", ct.c_uint8), ("b", ct.c_uint8), ("a", ct.c_uint8)]


class _Surface(ct.Structure):
    # SDL_Surface's prefix through the fields needed to read the raster.
    _fields_ = [
        ("flags", ct.c_uint32),
        ("format", ct.POINTER(ct.c_uint32)),
        ("w", ct.c_int),
        ("h", ct.c_int),
        ("pitch", ct.c_int),
        ("pixels", ct.c_void_p),
    ]


def _load(dll):
    with os.add_dll_directory(str(dll)):
        sdl = ct.CDLL(str(dll / "SDL2.dll"))
        ttf = ct.CDLL(str(dll / "SDL2_ttf.dll"))
    surface = ct.POINTER(_Surface)
    integer = ct.POINTER(ct.c_int)
    for api, name, arguments, result in (
        (sdl, "SDL_GetError", (), ct.c_char_p),
        (sdl, "SDL_LockSurface", (surface,), ct.c_int),
        (sdl, "SDL_UnlockSurface", (surface,), None),
        (sdl, "SDL_FreeSurface", (surface,), None),
        (ttf, "TTF_Init", (), ct.c_int),
        (ttf, "TTF_Quit", (), None),
        (ttf, "TTF_OpenFont", (ct.c_char_p, ct.c_int), ct.c_void_p),
        (ttf, "TTF_CloseFont", (ct.c_void_p,), None),
        (ttf, "TTF_SetFontHinting", (ct.c_void_p, ct.c_int), None),
        (ttf, "TTF_SizeUTF8", (ct.c_void_p, ct.c_char_p, integer, integer), ct.c_int),
        (ttf, "TTF_GlyphMetrics", (ct.c_void_p, ct.c_uint16, integer, integer, integer, integer, integer), ct.c_int),
        (ttf, "TTF_RenderUTF8_Shaded", (ct.c_void_p, ct.c_char_p, _Color, _Color), surface),
    ):
        entry = getattr(api, name)
        entry.argtypes = arguments
        entry.restype = result
    return sdl, ttf


class Fonts:
    """Open stock CJK fonts on demand at the caller's physical pixel sizes.

    Masks are byte-per-pixel glyph coverage, top to bottom and tightly packed
    left to right. The returned surface includes the native line height. It
    excludes game-specific styling, placement, clipping and shadows.
    """

    def __init__(self, game: Path):
        root = Path(game).resolve()
        self._dll = root / "bin/win64"
        self._fonts = root / "_packages/base/assets/fonts"
        self._handles = {}
        self._sdl = self._ttf = None

    def __enter__(self):
        if self._ttf is not None:
            raise RuntimeError("Fonts context is already active")
        if os.name != "nt":
            raise RuntimeError("Fonts requires the Windows game SDL libraries")
        sdl, ttf = _load(self._dll)
        if ttf.TTF_Init() != 0:
            message = (sdl.SDL_GetError() or b"unknown error").decode("utf8", "replace")
            raise RuntimeError(f"SDL_ttf initialization failed: {message}")
        self._sdl, self._ttf = sdl, ttf
        return self

    def __exit__(self, *_):
        for handle in self._handles.values():
            self._ttf.TTF_CloseFont(handle)
        self._handles.clear()
        self._ttf.TTF_Quit()
        self._sdl = self._ttf = None

    def _error(self, operation):
        detail = (self._sdl.SDL_GetError() or b"unknown error").decode("utf8", "replace")
        return RuntimeError(f"{operation} failed: {detail}")

    def _input(self, text, px, face):
        if self._ttf is None:
            raise RuntimeError("Use Fonts inside its context")
        if not isinstance(text, str) or any(ch in text for ch in "\x00\r\n"):
            raise ValueError("Provide one line of text without NUL characters")
        if type(px) is not int or not 1 <= px <= 0x7fffffff:
            raise ValueError("Font size must be a positive SDL integer in physical pixels")
        if face not in FACES:
            raise ValueError(f"Unknown stock face: {face!r}")
        key = face, px
        handle = self._handles.get(key)
        if handle is None:
            path = self._fonts / FACES[face]
            if not path.is_file():
                raise FileNotFoundError(path)
            handle = self._ttf.TTF_OpenFont(str(path).encode("utf8"), px)
            if not handle:
                raise self._error("TTF_OpenFont")
            self._ttf.TTF_SetFontHinting(handle, _LIGHT)
            self._handles[key] = handle
        return handle, text.encode("utf8")

    def _size(self, handle, text):
        width, height = ct.c_int(), ct.c_int()
        if self._ttf.TTF_SizeUTF8(handle, text, ct.byref(width), ct.byref(height)) != 0:
            raise self._error("TTF_SizeUTF8")
        return width.value, height.value

    def size(self, text: str, px: int, face: str = "serif_bold") -> tuple[int, int]:
        """Measure a single native SDL_ttf text run."""
        return self._size(*self._input(text, px, face))

    def glyph_metrics(self, char: str, px: int, face: str = "serif_bold") -> tuple[int, int]:
        """Return (left bearing, advance) via the game's BMP metrics API."""
        if not isinstance(char, str) or len(char) != 1 or ord(char) > 0xffff:
            raise ValueError("Provide one BMP character for TTF_GlyphMetrics")
        handle, _ = self._input(char, px, face)
        left, advance = ct.c_int(), ct.c_int()
        status = self._ttf.TTF_GlyphMetrics(handle, ord(char), ct.byref(left), None, None, None, ct.byref(advance))
        if status != 0:
            raise self._error("TTF_GlyphMetrics")
        return left.value, advance.value

    def mask(self, text: str, px: int, face: str = "serif_bold") -> tuple[int, int, bytes]:
        """Return actual Shaded coverage as (width, height, alpha bytes)."""
        handle, encoded = self._input(text, px, face)
        width, height = self._size(handle, encoded)
        if width == 0:
            return width, height, b""
        # The game passes the same white and black colors and consumes the
        # indexed surface as an A8 coverage mask.
        surface = self._ttf.TTF_RenderUTF8_Shaded(handle, encoded, _Color(255, 255, 255, 255),
                                                   _Color(0, 0, 0, 255))
        if not surface:
            raise self._error("TTF_RenderUTF8_Shaded")
        try:
            if self._sdl.SDL_LockSurface(surface) != 0:
                raise self._error("SDL_LockSurface")
            try:
                data = surface.contents
                w, h, pitch = data.w, data.h, data.pitch
                if (w <= 0 or h <= 0 or pitch < w or not data.pixels
                        or not data.format or data.format[0] != _INDEX8):
                    raise RuntimeError("Expected an indexed 8-bit SDL_ttf coverage surface")
                rows = ct.string_at(data.pixels, pitch*h)
                alpha = b"".join(rows[y:y+w] for y in range(0, len(rows), pitch))
                return w, h, alpha
            finally:
                self._sdl.SDL_UnlockSurface(surface)
        finally:
            self._sdl.SDL_FreeSurface(surface)
