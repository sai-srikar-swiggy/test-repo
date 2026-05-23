FROM jupyter/scipy-notebook:python-3.12

USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev && rm -rf /var/lib/apt/lists/*

USER jovyan
COPY requirements.txt /tmp/nb_requirements.txt
RUN pip install --no-cache-dir -r /tmp/nb_requirements.txt

EXPOSE 8888
CMD ["start-notebook.sh", "--NotebookApp.token=${JUPYTER_TOKEN}"]
