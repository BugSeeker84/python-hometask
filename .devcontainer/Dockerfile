# syntax=docker/dockerfile:1

FROM mcr.microsoft.com/devcontainers/python:3.13-trixie

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Ensure python tools and src are in path
ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src:$PYTHONPATH \
    VIRTUAL_ENV=/home/vscode/venv \
    PATH=/home/vscode/venv/bin:$PATH

# Create a virtual environment in the image
USER vscode
RUN uv venv /home/vscode/venv