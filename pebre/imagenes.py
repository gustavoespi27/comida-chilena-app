"""Abre, revisa y prepara fotos. Nada de lo que llega aquí es de confianza."""
import io
import warnings

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

try:  # fotos HEIC de iPhone
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

LADO = 224
MAX_BYTES = 15 * 1024 * 1024
MAX_PIXELES = 60_000_000  # las cámaras de 50 MP pasan; una imagen trampa de miles de millones, no
FORMATOS = ("jpg", "jpeg", "jfif", "jpe", "pjpeg", "pjp", "png", "webp", "bmp", "gif", "tif", "tiff", "heic", "heif")

# Bajo estos valores la foto se nota mala (ver scripts/calibrar_calidad.py).
MIN_LADO, OSCURA, CLARA, BORROSA = 140, 50, 215, 2.5


class ImagenInvalida(ValueError):
    """La foto no se puede usar. `codigo` dice por qué: vacia, pesada, enorme o ilegible."""

    def __init__(self, codigo):
        super().__init__(codigo)
        self.codigo = codigo


def abrir(contenido):
    """bytes -> imagen de Pillow ya cargada, o ImagenInvalida."""
    if not contenido:
        raise ImagenInvalida("vacia")
    if len(contenido) > MAX_BYTES:
        raise ImagenInvalida("pesada")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            imagen = Image.open(io.BytesIO(contenido))
            if imagen.width * imagen.height > MAX_PIXELES:  # se revisa antes de descomprimir
                raise ImagenInvalida("enorme")
            imagen.load()
    except ImagenInvalida:
        raise
    except Image.DecompressionBombError as e:
        raise ImagenInvalida("enorme") from e
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError, MemoryError) as e:
        raise ImagenInvalida("ilegible") from e
    return imagen


def a_rgb(imagen):
    """Endereza la foto, pone la transparencia en blanco y la deja en RGB de 8 bits."""
    imagen = ImageOps.exif_transpose(imagen)
    if imagen.mode.startswith("I"):  # 16 bits: Pillow recorta en 255 y quedaría todo blanco
        a = np.asarray(imagen).astype(np.float32)
        imagen = Image.fromarray((a / 257 if a.max() > 255 else a).clip(0, 255).astype(np.uint8))
    if imagen.mode in ("RGBA", "LA", "PA", "P", "La", "RGBa"):
        imagen = imagen.convert("RGBA")
        imagen = Image.alpha_composite(Image.new("RGBA", imagen.size, "white"), imagen)
    return imagen.convert("RGB")


def preparar(imagen):
    """Imagen -> tensor (1, 224, 224, 3) de 0 a 255; el motor normaliza por dentro."""
    return np.asarray(a_rgb(imagen).resize((LADO, LADO), Image.BILINEAR), dtype=np.float32)[None, ...]


def centro(imagen, parte=0.8):
    """La misma foto vista más de cerca: sin los bordes, donde suele haber mesa y cubiertos."""
    w, h = imagen.size
    margen = (1 - parte) / 2
    return imagen.crop((int(w * margen), int(h * margen), max(int(w * (1 - margen)), 1), max(int(h * (1 - margen)), 1)))


def nitidez(imagen):
    """Cuánto detalle fino hay (varianza del laplaciano, relativa al contraste), con el lado mayor en 320."""
    escala = 320 / max(imagen.size)
    if min(imagen.size) * escala < 3:
        return 0.0
    g = np.asarray(imagen.resize([round(v * escala) for v in imagen.size]).convert("L"), dtype=np.float32)
    lap = 4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    return float(100 * lap.var() / (g.var() + 25))


def problemas(imagen):
    """Defectos que explican una respuesta dudosa: "chica", "oscura", "clara" o "borrosa"."""
    imagen = a_rgb(imagen)
    luz = float(np.asarray(imagen.resize((32, 32)).convert("L"), dtype=np.float32).mean())
    p = []
    if min(imagen.size) < MIN_LADO:
        p.append("chica")
    if luz < OSCURA:
        p.append("oscura")
    elif luz > CLARA:
        p.append("clara")
    if nitidez(imagen) < BORROSA:
        p.append("borrosa")
    return p
