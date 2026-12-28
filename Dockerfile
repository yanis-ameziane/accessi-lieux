# Image de l'API : Python, les dépendances, puis le code du back-end
FROM python:3.13-slim

WORKDIR /app

# Les dépendances d'abord : Docker les garde en cache tant que ce fichier ne change pas
COPY Backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY Backend/ .

# L'API ne tourne pas en administrateur, et la base est rangée à part dans /data
RUN useradd --create-home api && mkdir /data && mv accessibilite.db /data/ && chown -R api /data
USER api
ENV DB_PATH=/data/accessibilite.db

EXPOSE 5000
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--access-logfile", "-", "app:app"]
