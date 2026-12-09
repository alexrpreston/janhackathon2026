FROM python:3.12-slim

WORKDIR /code

# Install build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    python3-dev \
    wget \
    && rm -rf /var/lib/apt/lists/*

COPY ./requirements.txt /code/requirements.txt

RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt

# Download model from Hugging Face
RUN wget -O /code/best_model.pth https://huggingface.co/alexrpreston/plantmd-model/resolve/main/best_model.pth

# Copy application code
COPY ./main.py /code/main.py
COPY ./classifier /code/classifier
COPY ./gemini /code/gemini

EXPOSE 8080

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "*"]
