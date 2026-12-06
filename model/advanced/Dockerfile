FROM python:3.12-slim

WORKDIR /repo
COPY requirements.txt .
COPY model/requirements.txt model/requirements.txt
COPY model/advanced/requirements.txt model/advanced/requirements.txt
RUN python -m pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu \
    -r model/advanced/requirements.txt
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 \
    && rm -rf /var/lib/apt/lists/*

ENV OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_satellite.py", "tests/test_advanced_satellite.py"]
