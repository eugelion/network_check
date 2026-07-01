LABEL description="Kubernetes Node Labeler Service"
LABEL version="1.0"
WORKDIR /app
COPY requirements.txt /app/
RUN pip install -r requirements.txt
COPY network-check.py /app/
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --retries=3 \
    CMD python3 -c "import sys; sys.exit(0)" || exit 1
ENTRYPOINT ["python3", "/app/network-check.py"]
CMD []