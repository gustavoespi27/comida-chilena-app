"""Pebre: reconoce comida chilena por foto y responde qué es, qué lleva y dónde probarla.

Capas (cada una usa solo las de arriba, y ninguna conoce la pantalla ni la red):

  catalogo, imagenes, decision    datos, fotos y reglas
  motor, busqueda, opiniones      lo que se puede hacer con ellos
  servicio                        los casos de uso; es lo único que usan app.py y api.py
"""
