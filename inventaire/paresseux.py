"""Modules lourds, chargés au premier usage seulement : l'appli s'ouvre plus vite.

Les imports sont écrits en toutes lettres pour que la fabrication de l'appli les voie.
"""


class _Requests:
    def __getattr__(self, nom: str):
        import requests
        return getattr(requests, nom)


class _PyMuPDF:
    def __getattr__(self, nom: str):
        import pymupdf
        return getattr(pymupdf, nom)


requests, pymupdf = _Requests(), _PyMuPDF()
