# Airflow image with the project's Python dependencies baked in.
FROM apache/airflow:2.10.5-python3.11

# Install extras against Airflow's official constraints so we never upgrade a package
# (pandas, SQLAlchemy, numpy...) to a version Airflow itself is not tested with.
COPY requirements-airflow.txt /tmp/requirements-airflow.txt
RUN pip install --no-cache-dir -r /tmp/requirements-airflow.txt \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.11.txt"
