from kafka.admin import KafkaAdminClient, NewTopic
from kafka.errors import TopicAlreadyExistsError
from model import TOPIC
admin = KafkaAdminClient(bootstrap_servers='127.0.0.1:9092')
try:
    admin.create_topics([NewTopic(TOPIC,1,1)])
except TopicAlreadyExistsError:
    pass
finally:
    admin.close()
print('Topic ready:', TOPIC)

