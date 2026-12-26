"""Catálogo de platos: se lee de datos/catalogo.json y se valida al cargar."""
import json
from dataclasses import dataclass, field
from pathlib import Path

RUTA = Path(__file__).resolve().parent / "datos" / "catalogo.json"
IDIOMAS = ("es", "en", "pt")


class CatalogoInvalido(ValueError):
    """El archivo del catálogo tiene un dato que falta o que no calza."""


@dataclass(frozen=True)
class Plato:
    id: str
    nombre: str
    emoji: str
    por_foto: bool        # False: se puede consultar, pero el motor no lo reconoce
    descripcion: dict     # {"es": ..., "en": ..., "pt": ...}
    categoria: str
    kcal: tuple           # rango estimado (mínimo, máximo) para la porción
    porcion: str
    contiene: tuple       # ingredientes de la receta tradicional
    puede_llevar: tuple   # ingredientes que lleva según la versión o el local
    zona: str
    lugar: str
    dato: str = ""
    frases: tuple = ()
    variante_de: str = ""  # id del plato base: la empanada de queso es una variante de la empanada

    @property
    def ingredientes(self):
        """Todo lo que hay que mirar si alguien evita un ingrediente."""
        return frozenset(self.contiene) | frozenset(self.puede_llevar)


@dataclass(frozen=True)
class Familia:
    """Platos que en una foto casi no se distinguen entre sí."""
    id: str
    emoji: str
    nombre: dict
    pista: dict
    platos: tuple
    por_dentro: bool = False  # solo se distinguen si se ve el relleno


@dataclass(frozen=True)
class Catalogo:
    platos: dict
    familias: dict
    categorias: dict
    porciones: dict
    ingredientes: dict
    zonas: dict
    lugares: dict
    por_foto: tuple = field(default=())

    def __post_init__(self):
        object.__setattr__(self, "por_foto", tuple(c for c, p in self.platos.items() if p.por_foto))

    def variantes(self, plato):
        """El plato base y todas sus variantes, incluido el mismo plato. Vacío si no tiene."""
        base = self.platos[plato].variante_de or plato
        grupo = (base, *(c for c, p in self.platos.items() if p.variante_de == base))
        return grupo if len(grupo) > 1 else ()


def cargar(ruta=RUTA):
    crudo = json.loads(Path(ruta).read_text(encoding="utf-8"))
    try:
        platos = {c: Plato(id=c, **{k: tuple(v) if isinstance(v, list) else v for k, v in p.items()})
                  for c, p in crudo.pop("platos").items()}
        familias = {c: Familia(id=c, **f | {"platos": tuple(f["platos"])}) for c, f in crudo.pop("familias").items()}
        catalogo = Catalogo(platos=platos, familias=familias, **crudo)
    except (KeyError, TypeError) as e:
        raise CatalogoInvalido(f"Falta o sobra un campo: {e}") from e
    errores = revisar(catalogo)
    if errores:
        raise CatalogoInvalido("; ".join(errores))
    return catalogo


def revisar(c):
    """Lista de problemas del catálogo (vacía si está bien)."""
    e = []
    for p in c.platos.values():
        for campo, validos in (("categoria", c.categorias), ("porcion", c.porciones), ("zona", c.zonas), ("lugar", c.lugares)):
            if getattr(p, campo) not in validos:
                e.append(f"{p.id}: {campo} desconocida ({getattr(p, campo)})")
        if not p.ingredientes <= set(c.ingredientes):
            e.append(f"{p.id}: ingrediente desconocido ({', '.join(sorted(p.ingredientes - set(c.ingredientes)))})")
        if set(p.contiene) & set(p.puede_llevar):
            e.append(f"{p.id}: un ingrediente está en 'contiene' y en 'puede_llevar'")
        if not p.nombre or any(not p.descripcion.get(i) for i in IDIOMAS):
            e.append(f"{p.id}: falta el nombre o la descripción en algún idioma")
        if len(p.kcal) != 2 or not 0 <= p.kcal[0] < p.kcal[1]:
            e.append(f"{p.id}: rango de calorías inválido")
        if p.por_foto and not p.frases:
            e.append(f"{p.id}: falta una frase para cuando se reconoce por foto")
        if p.variante_de and (p.variante_de not in c.platos or c.platos[p.variante_de].variante_de):
            e.append(f"{p.id}: 'variante_de' tiene que ser un plato base que exista ({p.variante_de})")
    for grupo in (c.categorias, c.porciones, c.ingredientes, c.zonas, c.lugares, *({"nombre": f.nombre, "pista": f.pista} for f in c.familias.values())):
        e += [f"{k}: falta la traducción a {i}" for k, textos in grupo.items() for i in IDIOMAS if not textos.get(i)]
    nombres = [p.nombre for p in c.platos.values()]
    e += [f"nombre repetido: {n}" for n in sorted({n for n in nombres if nombres.count(n) > 1})]
    miembros = [m for f in c.familias.values() for m in f.platos]
    e += [f"familia con un plato que no se reconoce por foto: {m}" for m in miembros if m not in c.por_foto]
    if len(miembros) != len(set(miembros)):
        e.append("un plato está en dos familias")
    if set(c.familias) & set(c.platos):  # el entrenamiento usa ambos nombres como etiqueta
        e.append("una familia se llama igual que un plato")
    return e
