FROM python:3.12-alpine
RUN apk add --no-cache iproute2 curl
WORKDIR /opt/branchwatch
COPY inventory.py .
CMD ["python", "-u", "inventory.py"]
