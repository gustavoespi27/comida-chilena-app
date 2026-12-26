"""Buscador de platos en español, inglés y portugués: tolera tildes, faltas de ortografía y frases como "sin gluten"."""
import re
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache

VACIAS = set("""a al algo algun alguna and  any are but can carta chile chilean chilena chilenas chileno chilenos come comer
 comida con cual cuales de del dish dishes do donde el en es esta este eat find food for good have hay i in is la las like lo los
 me menu mi muy near need o of on or para pero plato platos por probar que quiero rico recomienda se si some something soy tengo the
 thing tipica tipicas tipico tipicos to tradicional tradicionales traditional try typical un una uno unos want what where
 which with y""".split())

# Solo con la app en portugués: "as" es un sánguche chileno, y "no" significa "en el".
VACIAS_PT = set("""ao aos as busco chilenas chilenos comida como da das do dos e em eu fome gostaria mais meu minha na nas no nos nao o os ou
 posso prato pratos quais qual quero sou tem tenho tipico um uma uns umas voce""".split())

# Cómo pide la gente que algo NO lleve un ingrediente ("sin lactosa", "dairy free").
SINONIMOS = {
    "gluten": "gluten trigo wheat harina farinha",
    "lacteos": "lacteos lacteo lactosa lactose leche queso dairy milk cheese leite queijo laticinio laticinios",
    "huevo": "huevo huevos egg eggs ovo ovos", "pescado": "pescado pescados fish peixe peixes atun tuna atum salmon salmao",
    "mariscos": "mariscos marisco shellfish seafood camaron camarones shrimp shrimps camarao camaroes jaiba crab siri choritos mussels mexilhoes",
    "frutos_secos": "nueces nuez nuts nut almendra almendras almond almonds walnut walnuts mani peanut peanuts nozes castanha castanhas "
                    "amendoa amendoas amendoim avellana avellanas",
    "cerdo": "cerdo chancho pork jamon ham porco suina presunto", "vacuno": "vacuno beef res boi bovina", "cordero": "cordero lamb cordeiro",
    "pollo": "pollo chicken frango", "miel": "miel honey mel", "alcohol": "alcohol alcool",
}
CARNES = ("pescado", "mariscos", "cerdo", "vacuno", "cordero", "pollo", "otra_carne")
GRUPOS = {"carne": CARNES[2:], "carnes": CARNES[2:], "meat": CARNES[2:]}
DIETAS = {"vegetariano": CARNES, "vegano": (*CARNES, "lacteos", "huevo", "miel"), "celiaco": ("gluten",)}
PALABRA_DIETA = re.compile(r"(vegetarian|veggie|vegan|celiac|coeliac)[ao]?s?")
A_DIETA = {"vegetarian": "vegetariano", "veggie": "vegetariano", "vegan": "vegano", "celiac": "celiaco", "coeliac": "celiaco"}
A_INGREDIENTES = {w: (i,) for i, ws in SINONIMOS.items() for w in ws.split()} | GRUPOS


def normalizar(texto):
    """Minúsculas, sin tildes ni signos: "Charquicán" -> "charquican"."""
    texto = unicodedata.normalize("NFD", texto.lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in texto if not unicodedata.combining(c))).strip()


def raiz(palabra):
    """Junta singular y plural: "mariscos" y "marisco", "postres" y "postre"."""
    if len(palabra) > 5 and palabra.endswith("es"):
        return palabra[:-2]
    if len(palabra) > 4 and palabra.endswith("s"):
        palabra = palabra[:-1]
    return palabra[:-1] if len(palabra) > 3 and palabra[-1] in "aoe" else palabra


def sonido(palabra):
    """Letras que en Chile suenan igual quedan iguales: "casuela" y "cazuela", "sopaipiya" y "sopaipilla"."""
    for a, b in (("qu", "k"), ("ce", "se"), ("ci", "si"), ("ch", "1"), ("c", "k"), ("z", "s"), ("ll", "y"),
                 ("v", "b"), ("ge", "je"), ("gi", "ji"), ("h", ""), ("1", "ch")):
        palabra = palabra.replace(a, b)
    return re.sub(r"(.)\1", r"\1", palabra)


def separar_exclusiones(consulta, idioma="es"):
    """"postre sin gluten ni palta" -> (["postre"], {"gluten"}, ["palta"]).

    Devuelve qué buscar, qué ingredientes evitar y qué otras palabras no deben aparecer.
    """
    texto = normalizar(consulta)
    for frase, palabra in (("frutos secos|frutas secas|tree nuts?", "nueces"), ("frutos do mar", "mariscos"), ("carne bovina", "vacuno"), (r"carne de (\w+)", r"\1")):
        texto = re.sub(rf"\b(?:{frase})\b", palabra, texto)
    texto = re.sub(r"\b(\w+) (?:free|allergy)\b", r"sin \1", texto)
    texto = re.sub(r"\b(?:alergi(?:a|c[oa]s?) (?:al?|aos?|as)|allergic to|intolerante (?:al?|ao)|without)\b", "sin", texto)
    niegan = {"sin", "ni", "sem", "nem"} | ({"nao"} if idioma == "pt" else {"no"})
    vacias = VACIAS | VACIAS_PT if idioma == "pt" else VACIAS
    palabras, evitar, quitar = [], set(), []
    negando = lista = False  # lista: ya se negó algo; solo "y", "o", "ni" u otro ingrediente siguen la lista
    for w in texto.split():
        dieta = PALABRA_DIETA.fullmatch(w)
        if dieta:
            evitar |= set(DIETAS[A_DIETA[dieta[1]]])
        elif w in niegan:
            negando, lista = True, False
        elif w in ("con", "pero", "with", "but", "com", "mas"):
            negando = False
        elif w in ("y", "o", "and", "or", "e", "ou"):
            lista = False
        elif w in vacias or w in ("lleve", "lleven", "tenga", "tengan", "contenga"):
            continue
        elif negando and w in A_INGREDIENTES:
            evitar |= set(A_INGREDIENTES[w])
            lista = True
        elif negando and not lista:
            quitar.append(w)
            lista = True
        else:
            negando = False
            palabras.append(w)
    return palabras, evitar, quitar


class Buscador:
    def __init__(self, catalogo):
        self.catalogo = catalogo
        self.fichas = {}
        for p in catalogo.platos.values():
            texto = [*p.descripcion.values(), *catalogo.zonas[p.zona].values(), *catalogo.categorias[p.categoria].values(),
                     *(t for i in p.contiene for t in catalogo.ingredientes[i].values()),
                     *(["chancho"] if "cerdo" in p.contiene else [])]
            nombre = normalizar(p.nombre)
            # "No lleva chancho" o "sin palta" no significa que el plato tenga eso.
            texto = re.sub(r"\b(?:sin|no lleva|without|sem|nao leva) \w+", "", normalizar(" ".join(texto)))
            self.fichas[p.id] = (nombre, {raiz(w) for w in nombre.split()}, {raiz(w) for w in texto.split()})
        self.vocabulario = {w for _, a, b in self.fichas.values() for w in a | b}
        self.de_nombres = {w for _, a, _ in self.fichas.values() for w in a if len(w) > 3}
        self.corregir = lru_cache(2048)(self._corregir)

    def _corregir(self, palabra):
        """La palabra del catálogo que la persona quiso escribir, o la misma si no hay una clara."""
        r = raiz(palabra)
        if r in self.vocabulario or len(palabra) < 5 or any(w.startswith(palabra) for w in self.de_nombres):
            return r
        s = sonido(r)
        parecidas = sorted(((SequenceMatcher(None, s, sonido(w)).ratio(), w) for w in self.de_nombres
                            if abs(len(w) - len(r)) <= 2 and sonido(w)[0] == s[:1]
                            and SequenceMatcher(None, r, w).ratio() >= 0.7), reverse=True)
        return parecidas[0][1] if parecidas and parecidas[0][0] >= 0.85 else r

    def buscar(self, consulta="", evitar=(), idioma="es"):
        """Ids de los platos que calzan, del más al menos parecido.

        Lo que lleva (o puede llevar) un ingrediente evitado queda fuera. Sin palabras que buscar, con algo
        que evitar se devuelve todo lo que queda; sin nada, la lista vacía.
        """
        palabras, pedidos, quitar = separar_exclusiones(consulta, idioma)
        entera = normalizar(consulta)
        if any(entera == nombre for nombre, _, _ in self.fichas.values()):  # el nombre exacto manda ("As", "Barros Jarpa")
            palabras, quitar = entera.split(), []
        evitar = set(evitar) | pedidos
        quitar = {self.corregir(w) for w in quitar}
        quedan = [c for c, p in self.catalogo.platos.items()
                  if not evitar & p.ingredientes and not quitar & (self.fichas[c][1] | self.fichas[c][2])]
        if not palabras:
            return sorted(quedan, key=lambda c: self.catalogo.platos[c].nombre) if evitar or quitar else []
        raices = [self.corregir(w) for w in palabras]
        puntajes = {}
        for c in quedan:
            nombre, en_nombre, en_resto = self.fichas[c]
            puntos = [3 if w in en_nombre else 2 if w in en_resto
                      else 1 if len(w) > 2 and any(x.startswith(w) for x in en_nombre) else 0 for w in raices]
            if any(puntos):
                puntajes[c] = (all(puntos), sum(puntos) + 5 * (entera == nombre))
        # Si algún plato calza con todas las palabras, se dejan fuera los que calzan a medias.
        completos = {c for c, (todas, _) in puntajes.items() if todas}
        # En un empate va primero el plato base, después sus variantes ("empanada" -> la de pino). El id lo deja siempre igual.
        platos = self.catalogo.platos
        return sorted(completos or puntajes, key=lambda c: (-puntajes[c][1], bool(platos[c].variante_de), len(platos[c].nombre), c))
