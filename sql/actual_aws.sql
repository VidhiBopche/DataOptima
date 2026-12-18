CREATE TABLE IF NOT EXISTS actual_aws_observations (
 event_id CHAR(36) PRIMARY KEY,
 collected_at DATETIME(6) NOT NULL,
 observed_at DATETIME(6) NOT NULL,
 kind VARCHAR(64) NOT NULL,
 value DOUBLE NOT NULL,
 unit VARCHAR(32) NOT NULL,
 scope VARCHAR(512) NOT NULL,
 source VARCHAR(20) NOT NULL,
 INDEX ix_actual_collected (collected_at)
);
