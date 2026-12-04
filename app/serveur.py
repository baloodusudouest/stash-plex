"""Point d'entrée d'uvicorn : `uvicorn app.serveur:app` (réglages lus dans l'environnement)."""

from .main import creer_app

app = creer_app()
