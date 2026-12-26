"""Guarda si Pebre acertó o no, para saber qué platos mejorar.

No guarda fotos, nombres, direcciones IP ni ubicación: solo qué respondió y cuál era el plato.
"""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

NINGUNO = "ninguno"  # la foto no era de ningún plato del catálogo


class Opiniones:
    def __init__(self, ruta):
        self.ruta = str(ruta)
        Path(self.ruta).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._abrir()) as con, con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("""CREATE TABLE IF NOT EXISTS opiniones (
                id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, version TEXT NOT NULL, estado TEXT NOT NULL,
                sugerido TEXT, correcto TEXT NOT NULL)""")

    def _abrir(self):
        return sqlite3.connect(self.ruta, timeout=10)  # una conexión por uso: sirve con varios hilos

    def guardar(self, version, estado, sugerido, correcto):
        with closing(self._abrir()) as con, con:
            con.execute("INSERT INTO opiniones (fecha, version, estado, sugerido, correcto) VALUES (?, ?, ?, ?, ?)",
                        (datetime.now(timezone.utc).isoformat(timespec="seconds"), version, estado, sugerido, correcto))

    def resumen(self):
        """Por cada plato real: cuántas opiniones hay y en cuántas Pebre había acertado."""
        with closing(self._abrir()) as con:
            filas = con.execute("""SELECT correcto, COUNT(*), SUM(COALESCE(sugerido, ?) = correcto)
                                   FROM opiniones GROUP BY correcto ORDER BY COUNT(*) DESC, correcto""", (NINGUNO,)).fetchall()
        return [{"plato": c, "opiniones": n, "aciertos": a} for c, n, a in filas]


if __name__ == "__main__":  # python -m pebre.opiniones datos/opiniones.db
    import sys
    for fila in Opiniones(sys.argv[1]).resumen():
        print(f"{fila['plato']:28} {fila['aciertos']} aciertos de {fila['opiniones']}")
