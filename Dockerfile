FROM python:3.13

RUN mkdir /app/
WORKDIR /app

COPY src/Tsocalculationservice src/Tsocalculationservice
COPY pyproject.toml ./
COPY README.md ./
COPY requirements.txt ./
RUN pip install -r requirements.txt
RUN pip install ./

ENTRYPOINT python3 src/Tsocalculationservice/tsocalculationservice.py