# Start from the official Python 3.12 image based on Debian Bullseye
FROM mcr.microsoft.com/devcontainers/python:1-3.12-bookworm

# Install build dependencies and wget
RUN apt-get update && \
    apt-get install -y build-essential wget && \
    rm -rf /var/lib/apt/lists/*

# Install sqlite3 and development headers using apt
RUN apt-get update && \
    apt-get install -y sqlite3 libsqlite3-dev && \
    rm -rf /var/lib/apt/lists/*
