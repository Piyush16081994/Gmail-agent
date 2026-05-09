FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY gmail_calendar_agent ./gmail_calendar_agent
COPY .env.example ./.env.example

RUN mkdir -p /app/credentials /app/tokens /app/logs

EXPOSE 8080

CMD ["python", "-m", "gmail_calendar_agent", "--command", "run-daily", "--run-immediately"]
