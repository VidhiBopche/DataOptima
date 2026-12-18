import random
import uuid
from datetime import datetime, timezone

TOPIC = 'dataoptima-usage'
RATES = {'GET': 0.0004/1000, 'PUT': 0.005/1000, 'GLUE': 0.44}

def event():
    kind = random.choice(['GET','PUT','GLUE'])
    units = random.randint(1,1000) if kind != 'GLUE' else round(random.uniform(.1, 5),3)
    if random.random() < .05:
        units *= 20
    return dict(event_id=str(uuid.uuid4()), event_time=datetime.now(timezone.utc).isoformat(), kind=kind, units=units, source='SIMULATED')
