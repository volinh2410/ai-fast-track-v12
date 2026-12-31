FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV JIRA_INPROCESS=1

COPY requirements.txt /app/requirements.txt
COPY practice/week03/requirements.txt /app/practice/week03/requirements.txt
COPY practice/week04/requirements.txt /app/practice/week04/requirements.txt
COPY practice/week05/requirements.txt /app/practice/week05/requirements.txt
COPY practice/week06/requirements.txt /app/practice/week06/requirements.txt
COPY practice/week07/requirements.txt /app/practice/week07/requirements.txt

RUN pip install --no-cache-dir -r /app/requirements.txt \
    -r /app/practice/week03/requirements.txt \
    -r /app/practice/week05/requirements.txt \
    -r /app/practice/week06/requirements.txt \
    -r /app/practice/week07/requirements.txt

COPY app /app/app
COPY data /app/data
COPY practice /app/practice
COPY scripts /app/scripts
COPY evidence /app/evidence
COPY pytest.ini /app/pytest.ini

EXPOSE 8027
HEALTHCHECK --interval=30s --timeout=5s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8027/health')"

CMD ["python", "-m", "uvicorn", "main:app", "--app-dir", "practice/week07", "--host", "0.0.0.0", "--port", "8027"]
