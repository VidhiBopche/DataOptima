import json, time
from kafka import KafkaProducer
from model import event, TOPIC

def main():
    p = KafkaProducer(bootstrap_servers='127.0.0.1:9092', value_serializer=lambda x: json.dumps(x).encode(), acks='all')
    try:
        while True:
            e = event()
            p.send(TOPIC,e).get(timeout=15)
            print(e, flush=True)
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        p.close()
if __name__ == '__main__': main()

