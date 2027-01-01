# syntax=docker/dockerfile:1
# ---------- Étape 1 : dépendances Python en roues ----------
FROM python:3.12-slim-bookworm AS roues
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

# ---------- Étape 2 : image d'exécution ----------
FROM python:3.12-slim-bookworm
LABEL org.opencontainers.image.title="stash-plex" \
      org.opencontainers.image.description="Fournisseur de métadonnées Plex qui lit Stash" \
      org.opencontainers.image.source="https://github.com/baloodusudouest/stash-plex" \
      org.opencontainers.image.licenses="AGPL-3.0-only"

RUN apt-get update && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --no-create-home stashplex

COPY --from=roues /wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels

WORKDIR /app
COPY app ./app

ENV TZ=Europe/Paris \
    PYTHONUNBUFFERED=1 \
    STASH_PLEX_PORT=8108

# Dossier de la mémoire (file, relevé des noms) : à monter en volume, sinon il est perdu à chaque mise à jour.
RUN mkdir -p /donnees && chown stashplex /donnees
ENV STASH_PLEX_DONNEES=/donnees

USER stashplex
EXPOSE 8108
HEALTHCHECK --interval=60s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('STASH_PLEX_PORT','8108'), timeout=4)" || exit 1

# Un seul processus : l'index vit en mémoire, la file et le relevé des noms dans /donnees.
CMD ["sh", "-c", "exec uvicorn app.serveur:app --host 0.0.0.0 --port ${STASH_PLEX_PORT} --no-access-log"]
