FROM python:3.12-slim

# LibreOffice does the DOCX -> PDF conversion (docx2pdf needs Windows + MS Word, so it can't run here).
# Carlito is metric-compatible with Calibri; Aptos (the template font) is mapped to it below.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libreoffice-writer \
        fonts-crosextra-carlito fonts-liberation fonts-dejavu-core fonts-noto-color-emoji \
    && rm -rf /var/lib/apt/lists/*

RUN printf '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n  <alias binding="same"><family>Aptos</family><prefer><family>Carlito</family></prefer></alias>\n  <alias binding="same"><family>Aptos Display</family><prefer><family>Carlito</family></prefer></alias>\n</fontconfig>\n' > /etc/fonts/local.conf \
    && fc-cache -f

RUN useradd --create-home app && mkdir /data && chown app:app /data
ENV HOME=/home/app \
    DB_PATH=/data/reports.db \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
USER app

EXPOSE 5000
# Long timeout: PageSpeed can retry up to 3 x 60s
CMD ["gunicorn", "-b", "0.0.0.0:5000", "--workers", "2", "--threads", "4", "--timeout", "300", "app:app"]
