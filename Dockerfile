FROM python:3.12-slim
LABEL io.modelcontextprotocol.server.name="io.github.axeautomate1-ui/binance-liquidation-price"
LABEL org.opencontainers.image.source="https://github.com/axeautomate1-ui/binance-liquidation-price"
LABEL org.opencontainers.image.description="MCP server: exact Binance USD-M futures liquidation price, public data only"
LABEL org.opencontainers.image.licenses="MIT"
RUN pip install --no-cache-dir "mcp<2"
WORKDIR /app
COPY binliq.py mcp_server.py ./
ENTRYPOINT ["python", "mcp_server.py"]
