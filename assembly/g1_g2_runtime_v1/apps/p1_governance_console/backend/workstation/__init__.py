"""Poste de travail Obsidia (UI-R02) : adaptateurs minces entre l'interface et les outils réels de la machine.

Aucune décision n'est prise ici : KX108 reste la seule autorité. Ces modules observent, lancent à la demande
explicite de la personne et rapportent ce qui est constaté. Une valeur non observable est rendue « inconnue ».
"""
from .routes import install_workstation

__all__ = ["install_workstation"]
