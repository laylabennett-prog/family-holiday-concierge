FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

RUN addgroup --system concierge && adduser --system --ingroup concierge concierge

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY holiday_concierge ./holiday_concierge

RUN chown -R concierge:concierge /app

USER concierge

EXPOSE 8080

CMD ["sh", "-c", "adk api_server --host 0.0.0.0 --port ${PORT} ."]
