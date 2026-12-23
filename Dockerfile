# The same image runs every company. Settings and secrets come from the environment.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
# Only what the running app needs. Versions still come from the one reviewed list.
RUN pip install --no-cache-dir --disable-pip-version-check -c requirements.txt \
      django waitress "psycopg[binary]" segno pypdf openpyxl defusedxml psutil tzdata \
    && useradd --system --uid 10001 --no-create-home app
COPY manage.py ./
COPY hire hire
COPY ats ats
COPY templates templates
RUN chmod -R a+rX /app
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz/', timeout=4)"]
# The proxy is the only way in, so its word on the visitor's address and HTTPS is trusted.
CMD ["python", "-m", "waitress", "--listen=0.0.0.0:8000", "--threads=8", \
     "--trusted-proxy=*", "--trusted-proxy-count=1", \
     "--trusted-proxy-headers=x-forwarded-for x-forwarded-proto", \
     "--clear-untrusted-proxy-headers", "hire.wsgi:application"]
