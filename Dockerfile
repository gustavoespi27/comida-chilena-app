# API de Pebre:  docker build -t pebre app && docker run -p 8000:8000 -v pebre:/datos pebre
FROM python:3.12-slim
WORKDIR /pebre
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY api.py ./
COPY pebre ./pebre
COPY modelo ./modelo
RUN useradd --create-home pebre && mkdir /datos && chown pebre /datos
USER pebre
ENV PEBRE_OPINIONES=/datos/opiniones.db
EXPOSE 8000
HEALTHCHECK --start-period=20s CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/v1/salud', timeout=5)"
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
