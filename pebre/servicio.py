"""Los casos de uso de Pebre. Devuelve diccionarios listos para mostrar, en español, inglés o portugués.

Todo lo que ve la persona sale de aquí: la app web, la API y una futura app de celular muestran lo mismo.
"""
from urllib.parse import quote_plus

from . import catalogo as _catalogo
from .busqueda import Buscador
from .imagenes import ImagenInvalida, abrir, problemas
from .motor import Motor
from .opiniones import NINGUNO

ERRORES = {
    "vacia": ("No me llegó ninguna foto. Prueba a subirla de nuevo.", "I didn't get a photo. Please try uploading it again.",
              "Não recebi nenhuma foto. Tente enviar de novo."),
    "pesada": ("La foto pesa demasiado. El máximo son 15 MB.", "That photo is too large. The limit is 15 MB.",
               "A foto é pesada demais. O máximo são 15 MB."),
    "enorme": ("La foto tiene demasiada resolución. Prueba con una de menos de 60 megapíxeles.",
               "That photo has too many pixels. Try one under 60 megapixels.",
               "A foto tem resolução demais. Tente uma com menos de 60 megapixels."),
    "ilegible": ("No pude abrir esa imagen: puede estar dañada o incompleta. Prueba con otra foto.",
                 "I couldn't open that image: it may be damaged or incomplete. Try another photo.",
                 "Não consegui abrir essa imagem: pode estar danificada ou incompleta. Tente outra foto."),
}
CONSEJOS = {
    "chica": ("La foto es muy chica: súbela en su tamaño original.", "The photo is very small: upload it at its original size.",
              "A foto é muito pequena: envie no tamanho original."),
    "oscura": ("La foto está oscura: prueba con más luz.", "The photo is dark: try with more light.",
               "A foto está escura: tente com mais luz."),
    "clara": ("La foto tiene demasiada luz: evita el flash o el sol directo.", "The photo is too bright: avoid flash or direct sun.",
              "A foto tem luz demais: evite o flash ou o sol direto."),
    "borrosa": ("La foto se ve borrosa: afirma el celular y espera a que enfoque.", "The photo looks blurry: hold the phone still and let it focus.",
                "A foto está borrada: segure firme o celular e espere focar."),
}
ENCUADRE = ("Acércate hasta que el plato llene la foto.", "Move closer until the dish fills the photo.",
            "Chegue mais perto até o prato preencher a foto.")
AVISO = ("Las calorías son estimaciones y los ingredientes, los de la receta tradicional. "
         "Si tienes alergias, pregunta siempre en el local.",
         "Calories are estimates and ingredients follow the traditional recipe. "
         "If you have allergies, always ask the restaurant.",
         "As calorias são estimativas e os ingredientes, os da receita tradicional. "
         "Se você tem alergias, pergunte sempre no restaurante.")
OJO = {
    "duda": ("Como no estoy seguro del plato, ojo: también podría llevar ",
             "Since I'm not sure about the dish, note that it could also contain ",
             "Como não tenho certeza do prato, atenção: também pode levar "),
    "relleno": ("El relleno cambia según el local. Pregunta antes de comer, porque también podría llevar ",
                "Fillings vary from place to place. Ask before eating, because it could also contain ",
                "O recheio muda de um lugar para outro. Pergunte antes de comer, porque também pode levar "),
}
MAYORES = ("Contiene alcohol: solo para mayores de 18 años.", "Contains alcohol: adults over 18 only.",
           "Contém álcool: só para maiores de 18 anos.")


class NoExiste(KeyError):
    """Se pidió un plato, un ingrediente o un idioma que no existe."""


def _i(idioma):
    if idioma not in _catalogo.IDIOMAS:
        raise NoExiste(f"idioma: {idioma}")
    return _catalogo.IDIOMAS.index(idioma)


def error(codigo, idioma="es"):
    return ERRORES[codigo][_i(idioma)]


def mapa(nombre):
    """Búsqueda en Google Maps: el teléfono la abre alrededor de donde está la persona."""
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(f"{nombre} comida chilena")


class Pebre:
    def __init__(self, catalogo=None, motor=None, opiniones=None):
        self.catalogo = catalogo or _catalogo.cargar()
        self.motor = motor or Motor({f.id: f.platos for f in self.catalogo.familias.values()},
                                    [f.id for f in self.catalogo.familias.values() if f.por_dentro])
        if set(self.motor.clases) != set(self.catalogo.por_foto):
            distintos = sorted(set(self.motor.clases) ^ set(self.catalogo.por_foto))
            raise _catalogo.CatalogoInvalido(f"El modelo y el catálogo no tienen los mismos platos: {', '.join(distintos)}")
        self.opiniones = opiniones
        self.buscador = Buscador(self.catalogo)

    # ---------- consultar ----------
    def _plato(self, clave):
        try:
            return self.catalogo.platos[clave]
        except KeyError:
            raise NoExiste(f"plato: {clave}") from None

    def _ingredientes(self, claves, idioma):
        return [{"id": i, "nombre": n[idioma]} for i, n in self.catalogo.ingredientes.items() if i in claves]

    def plato(self, clave, idioma="es"):
        """La ficha completa de un plato."""
        p, i, c = self._plato(clave), _i(idioma), self.catalogo
        return {
            "id": p.id, "nombre": p.nombre, "emoji": p.emoji, "por_foto": p.por_foto,
            "descripcion": p.descripcion[idioma], "dato": p.dato if idioma == "es" else "",
            "categoria": {"id": p.categoria, "nombre": c.categorias[p.categoria][idioma]},
            "calorias": {"min": p.kcal[0], "max": p.kcal[1], "porcion": c.porciones[p.porcion][idioma]},
            "contiene": self._ingredientes(p.contiene, idioma),
            "puede_llevar": self._ingredientes(p.puede_llevar, idioma),
            "zona": c.zonas[p.zona][idioma], "donde": c.lugares[p.lugar][idioma], "mapa": mapa(p.nombre),
            "aviso_alcohol": MAYORES[i] if p.categoria == "bebidas" and "alcohol" in p.contiene else "",
            "aviso": AVISO[i],
            "variantes": self._resumen(v for v in c.variantes(clave) if v != clave),
        }

    def _resumen(self, claves):
        return [{"id": p.id, "nombre": p.nombre, "emoji": p.emoji} for p in map(self._plato, claves)]

    def buscar(self, consulta="", evitar=(), idioma="es"):
        _i(idioma)
        desconocidos = set(evitar) - set(self.catalogo.ingredientes)
        if desconocidos:
            raise NoExiste(f"ingrediente: {', '.join(sorted(desconocidos))}")
        return [self.plato(c, idioma) for c in self.buscador.buscar(consulta, evitar, idioma)]

    def carta(self, idioma="es"):
        """Todos los platos, por sección y en orden alfabético."""
        _i(idioma)
        platos = sorted(self.catalogo.platos.values(), key=lambda p: p.nombre)
        return [{"id": k, "nombre": n[idioma], "platos": [
            {"id": p.id, "nombre": p.nombre, "emoji": p.emoji, "por_foto": p.por_foto} for p in platos if p.categoria == k]}
            for k, n in self.catalogo.categorias.items()]

    def ingredientes(self, idioma="es"):
        _i(idioma)
        return self._ingredientes(self.catalogo.ingredientes, idioma)

    # ---------- reconocer ----------
    def identificar(self, contenido, idioma="es"):
        """bytes de una foto -> qué es, qué tan seguro está y qué puede hacer la persona ahora."""
        i = _i(idioma)
        imagen = abrir(contenido)
        r = self.motor.analizar(imagen)
        defectos = [] if r.estado == "segura" else problemas(imagen)
        consejos = [CONSEJOS[d][i] for d in defectos]
        salida = {"estado": r.estado, "version": self.motor.version, "plato": None, "familia": None, "candidatos": [],
                  "opciones": [], "ojo_con": [], "aviso_ojo": "", "consejos": consejos, "ajena": round(r.ajena, 4)}
        if r.estado == "ajena":  # si no la conoce, no sugiere ningún plato
            n = len(self.motor.clases)
            return salida | {
                "titulo": ("Esto no es de mi recetario", "This isn't in my cookbook", "Isto não está no meu livro de receitas")[i],
                "mensaje": (f"Esta foto no corresponde a mi dataset: no es ninguno de los {n} platos que conozco.",
                            f"This photo doesn't match any of the {n} Chilean dishes I can recognize.",
                            f"Esta foto não é de nenhum dos {n} pratos chilenos que eu reconheço.")[i]}
        p = self._plato(r.plato)
        orden = r.probabilidades.argsort()[::-1]
        candidatos = [(self.motor.clases[j], float(r.probabilidades[j])) for j in orden[:3]]
        salida |= {"plato": self.plato(p.id, idioma), "candidatos": [
            {"id": c, "nombre": self._plato(c).nombre, "emoji": self._plato(c).emoji, "probabilidad": round(q, 4)}
            for c, q in candidatos], "parecida": r.vecino}
        if r.estado == "segura":
            salida |= {"titulo": f"{p.emoji} {p.nombre}",
                       "mensaje": (p.frases[int(1e6 * candidatos[0][1]) % len(p.frases)], "That's what I see!", "É isso que eu vejo!")[i]}
            posibles = [p.id]
        elif r.estado == "familia":
            f = self.catalogo.familias[r.familia]
            posibles = f.platos
            salida |= {"familia": {"id": f.id, "nombre": f.nombre[idioma]}, "consejos": [*consejos, f.pista[idioma]],
                       "titulo": f"{f.emoji} {f.nombre[idioma]}",
                       "mensaje": (f"De eso estoy seguro, pero no se ve el relleno. Por fuera parece {p.nombre.lower()}.",
                                   f"I'm sure about that, but I can't see the filling. From the outside it looks like {p.nombre}.",
                                   f"Disso tenho certeza, mas não dá para ver o recheio. Por fora parece {p.nombre}.")[i] if r.tapado else
                                  (f"De eso estoy seguro, pero no del tipo. Me inclino por {p.nombre.lower()}.",
                                   f"I'm sure about that, but not about the exact type. My best guess is {p.nombre}.",
                                   f"Disso tenho certeza, mas não do tipo. Meu palpite é {p.nombre}.")[i]}
        else:
            posibles = [c for c, q in candidatos if q >= 0.05]
            salida |= {"consejos": consejos or [ENCUADRE[i]], "titulo": (f"¿{p.emoji} {p.nombre}?", *[f"{p.emoji} {p.nombre}?"] * 2)[i],
                       "mensaje": (f"Diría que es {p.nombre.lower()}, pero no estoy seguro. Tómalo con pinzas.",
                                   f"It could be {p.nombre}, but I'm not sure. Take it with a grain of salt.",
                                   f"Eu diria que é {p.nombre}, mas não tenho certeza.")[i]}
        # Lo que podría ser: cada plato posible con sus variantes, partiendo por el sugerido.
        opciones = list(dict.fromkeys([p.id, *(v for c in posibles for v in (c, *self.catalogo.variantes(c)))]))
        salida["opciones"] = self._resumen(opciones) if len(opciones) > 1 else []
        # Se avisa de los ingredientes de todas si hay dudas, o si el relleno cambia de un local a otro.
        por_dentro = any(p.id in f.platos for f in self.catalogo.familias.values() if f.por_dentro)
        if r.estado != "segura" or por_dentro:
            todos = frozenset().union(*(self._plato(c).ingredientes for c in opciones))
            salida["ojo_con"] = self._ingredientes(todos - (set(p.contiene) if por_dentro else p.ingredientes), idioma)
        if salida["ojo_con"]:
            salida["aviso_ojo"] = OJO["relleno" if por_dentro else "duda"][i] + ", ".join(x["nombre"] for x in salida["ojo_con"]) + "."
        return salida

    # ---------- aprender ----------
    def opinar(self, estado, sugerido, correcto):
        """La persona cuenta qué plato era de verdad (`correcto`: id del plato o "ninguno")."""
        if self.opiniones is None:
            raise RuntimeError("Esta instalación no guarda opiniones.")
        if estado not in ("segura", "familia", "dudosa", "ajena"):
            raise NoExiste(f"estado: {estado}")
        if correcto != NINGUNO:
            self._plato(correcto)
        if sugerido is not None:
            self._plato(sugerido)
        self.opiniones.guardar(self.motor.version, estado, None if estado == "ajena" else sugerido, correcto)

    def informacion(self):
        """Datos del modelo, para mostrar sin exagerar qué tan bueno es."""
        return {"version": self.motor.version, "platos_por_foto": len(self.motor.clases), "platos": len(self.catalogo.platos),
                "motor": self.motor.info["motor"], "fotos": self.motor.info["fotos_platos"], "prueba": self.motor.info["prueba"]}


__all__ = ["ImagenInvalida", "NoExiste", "Pebre", "error", "mapa"]
