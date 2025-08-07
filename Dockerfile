FROM python:3.11-slim

WORKDIR /app

COPY ./bot/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ./bot /app

COPY ./tests /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
