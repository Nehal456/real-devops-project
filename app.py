import os
import time
import json
from flask import Flask, jsonify
import psycopg2
import redis
from prometheus_flask_exporter import PrometheusMetrics
from kafka import KafkaProducer

app = Flask(__name__)
PrometheusMetrics(app)

# Redis Connection
redis_client = redis.Redis(host='redis-master', port=6379, db=0, decode_responses=True)

# Kafka Producer Connection
try:
    producer = KafkaProducer(
        bootstrap_servers='172.18.0.1:9092', 
        value_serializer=lambda v: json.dumps(v).encode('utf-8'),
        request_timeout_ms=5000 
    )
except Exception as e:
    print(f"Kafka not available at startup: {e}")
    producer = None

@app.route('/')
def hello():
    # 1. Send an event to Kafka
    if producer:
        try:
            event = {"event": "API_HIT", "endpoint": "/", "status": "success"}
            producer.send('app-logs', event)
            producer.flush(timeout=3)
            print("✅ Sent event to Kafka!")
        except Exception as e:
            print(f"⚠️ Failed to send to Kafka: {e}")

    # 2. Check Redis Cache
    try:
        cached_message = redis_client.get('message')
        if cached_message:
            return jsonify({"status": "success", "message": cached_message, "source": "cache"})
    except Exception as e:
        print(f"⚠️ Redis is down ({e}). Falling back to Database.")

    # 3. Fallback message
    message = "Hello from the Real DevOps Project!"
    
    try:
        redis_client.set('message', message, ex=60)
    except Exception:
        pass
        
    return jsonify({"status": "success", "message": message, "source": "database"})

@app.route('/health')
def health():
    return jsonify({"status": "healthy"}), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, threaded=True)
