# bench-v4-python: Python 3.13 + pytest + pyyaml (tarefas python, sql e produtividade)
FROM python:3.13-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN pip install pytest==9.2.0 pyyaml==6.0.3 \
 && groupadd -g 1000 bench && useradd -m -u 1000 -g 1000 -s /bin/sh bench \
 && mkdir -p /work && chown bench:bench /work
USER bench
WORKDIR /work
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "testes_ocultos"]
