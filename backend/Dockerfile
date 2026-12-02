FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn==27.0.1
COPY run.py .
COPY guess/ guess/
COPY repository/ repository/
COPY backend/gunicorn.conf.py .
USER 65534:65534
EXPOSE 5000
CMD ["gunicorn", "--config", "gunicorn.conf.py", "run:app"]
