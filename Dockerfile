FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "mcp<2"
COPY binliq.py mcp_server.py ./
ENTRYPOINT ["python", "mcp_server.py"]
