FROM python:3.12-slim
WORKDIR /app
COPY rfma ./rfma
ENV PYTHONUNBUFFERED=1 PORT=8000
EXPOSE 8000
CMD ["python", "-m", "rfma.gateway"]
