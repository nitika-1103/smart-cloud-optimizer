FROM python:3.11-slim
WORKDIR /app
RUN apt-get update \
 && apt-get install -y --no-install-recommends iproute2 iputils-ping \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY worker.py job_runners.py netem.sh /app/
RUN chmod +x /app/netem.sh
ENV PYTHONUNBUFFERED=1
ENTRYPOINT ["/app/netem.sh"]
CMD ["python", "worker.py"]
