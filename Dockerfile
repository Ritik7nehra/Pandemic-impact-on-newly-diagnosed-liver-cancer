# The Streamlit dashboard in a container. The image holds code only: no data file is copied in.
#
#   docker build -t liver-dashboard .
#   docker run --rm -p 8501:8501 liver-dashboard                 # made-up records
#   docker run --rm -p 8501:8501 \
#     -v "$PWD/covid-liver.csv:/app/covid-liver.csv:ro" \
#     -v "$PWD/covid_liver_clean.csv:/app/covid_liver_clean.csv:ro" liver-dashboard   # the study data, read-only
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY app.py ./
COPY plc ./plc
COPY .streamlit/config.toml ./.streamlit/config.toml

RUN useradd --create-home viewer
USER viewer

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"

# With no data mounted, fabricate records so the dashboard still runs. The page says they are not the study results.
CMD ["sh", "-c", "if [ -z \"$PLC_DATA_PATH\" ] && [ ! -f covid_liver_clean.csv ]; then python -m plc.synthetic --output /tmp/synthetic.csv && export PLC_DATA_PATH=/tmp/synthetic.csv; fi; exec streamlit run app.py --server.address=0.0.0.0 --server.port=8501 --server.headless=true"]
