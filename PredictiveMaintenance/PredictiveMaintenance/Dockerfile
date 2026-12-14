FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY maintenance ./maintenance

# The model is trained while the image is built, so the API starts ready to serve.
RUN python -m maintenance.train

RUN useradd --create-home app && mkdir /data && chown app:app /data
USER app

EXPOSE 8000
CMD ["uvicorn", "maintenance.api:app", "--host", "0.0.0.0", "--port", "8000"]
