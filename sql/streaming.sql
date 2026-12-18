CREATE TABLE IF NOT EXISTS streaming_usage (
 event_id VARCHAR(36) PRIMARY KEY,
 event_time DATETIME(6) NOT NULL,
 kind VARCHAR(8) NOT NULL,
 units DOUBLE NOT NULL,
 estimated_cost DOUBLE NOT NULL,
 anomaly BOOLEAN NOT NULL,
 source VARCHAR(20) NOT NULL,
 INDEX ix_stream_time(event_time)
);
