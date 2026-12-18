-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: localhost    Database: dataoptima
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `format_optimization_savings`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `format_optimization_savings` (
  `savings_id` bigint NOT NULL AUTO_INCREMENT,
  `scenario` varchar(50) NOT NULL,
  `region` varchar(30) NOT NULL,
  `file_format` varchar(20) NOT NULL,
  `original_gb` decimal(20,10) DEFAULT NULL,
  `optimized_gb` decimal(20,10) DEFAULT NULL,
  `reduction_percentage` decimal(10,6) DEFAULT NULL,
  `price_per_gb` decimal(10,6) DEFAULT NULL,
  `original_monthly_cost` decimal(20,10) DEFAULT NULL,
  `optimized_monthly_cost` decimal(20,10) DEFAULT NULL,
  `monthly_savings` decimal(20,10) DEFAULT NULL,
  `annual_savings` decimal(20,10) DEFAULT NULL,
  `integrity_status` varchar(30) DEFAULT NULL,
  `estimate_type` varchar(50) DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`savings_id`),
  UNIQUE KEY `scenario` (`scenario`,`region`,`file_format`)
) ENGINE=InnoDB AUTO_INCREMENT=16 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `glue_cost_recommendations`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `glue_cost_recommendations` (
  `recommendation_id` bigint NOT NULL AUTO_INCREMENT,
  `job_name` varchar(255) NOT NULL,
  `region` varchar(30) NOT NULL,
  `current_workers` int DEFAULT NULL,
  `recommended_workers` int DEFAULT NULL,
  `current_monthly_cost` decimal(20,8) DEFAULT NULL,
  `estimated_monthly_cost` decimal(20,8) DEFAULT NULL,
  `potential_monthly_savings` decimal(20,8) DEFAULT NULL,
  `potential_annual_savings` decimal(20,8) DEFAULT NULL,
  `recommendation` varchar(500) DEFAULT NULL,
  `data_source` varchar(30) DEFAULT NULL,
  `approval_status` varchar(30) DEFAULT 'PENDING',
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`recommendation_id`),
  UNIQUE KEY `region` (`region`,`job_name`,`data_source`)
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `glue_job_runs`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `glue_job_runs` (
  `run_id` bigint NOT NULL AUTO_INCREMENT,
  `aws_run_id` varchar(255) NOT NULL,
  `job_name` varchar(255) NOT NULL,
  `region` varchar(30) NOT NULL,
  `worker_type` varchar(30) DEFAULT NULL,
  `number_of_workers` int DEFAULT NULL,
  `total_dpus` decimal(12,4) DEFAULT NULL,
  `execution_time_seconds` bigint DEFAULT NULL,
  `dpu_seconds` decimal(20,4) DEFAULT NULL,
  `job_status` varchar(30) DEFAULT NULL,
  `started_at` datetime DEFAULT NULL,
  `completed_at` datetime DEFAULT NULL,
  `data_source` varchar(30) NOT NULL,
  `collected_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`run_id`),
  UNIQUE KEY `region` (`region`,`job_name`,`aws_run_id`,`data_source`)
) ENGINE=InnoDB AUTO_INCREMENT=151 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `glue_pricing`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `glue_pricing` (
  `pricing_id` int NOT NULL AUTO_INCREMENT,
  `region` varchar(30) NOT NULL,
  `execution_class` varchar(30) NOT NULL,
  `price_per_dpu_hour` decimal(10,6) DEFAULT NULL,
  `price_source` varchar(30) DEFAULT NULL,
  `aws_sku` varchar(50) DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`pricing_id`),
  UNIQUE KEY `region` (`region`,`execution_class`)
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `s3_dependency_coverage`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `s3_dependency_coverage` (
  `coverage_id` bigint NOT NULL AUTO_INCREMENT,
  `bucket_name` varchar(63) NOT NULL,
  `object_key` varchar(1024) NOT NULL,
  `review_completed` tinyint(1) DEFAULT '0',
  `reviewed_at` datetime DEFAULT NULL,
  PRIMARY KEY (`coverage_id`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `s3_duplicate_savings`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `s3_duplicate_savings` (
  `recommendation_id` bigint NOT NULL AUTO_INCREMENT,
  `bucket_name` varchar(63) NOT NULL,
  `region` varchar(30) NOT NULL,
  `content_hash` char(64) NOT NULL,
  `total_copies` int NOT NULL,
  `redundant_copies` int NOT NULL,
  `redundant_bytes` bigint NOT NULL,
  `monthly_savings` decimal(20,10) NOT NULL,
  `annual_savings` decimal(20,10) NOT NULL,
  `recommendation_status` varchar(50) DEFAULT 'REVIEW_REQUIRED',
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`recommendation_id`),
  UNIQUE KEY `bucket_name` (`bucket_name`,`content_hash`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `s3_lifecycle_recommendations`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `s3_lifecycle_recommendations` (
  `recommendation_id` bigint NOT NULL AUTO_INCREMENT,
  `bucket_name` varchar(63) NOT NULL,
  `object_key` varchar(1024) NOT NULL,
  `object_hash` binary(32) NOT NULL,
  `region` varchar(30) NOT NULL,
  `size_bytes` bigint NOT NULL,
  `age_days` int DEFAULT NULL,
  `monthly_get_requests` bigint DEFAULT NULL,
  `access_data_source` varchar(30) DEFAULT NULL,
  `current_storage_class` varchar(50) DEFAULT NULL,
  `recommended_storage_class` varchar(50) DEFAULT NULL,
  `current_monthly_cost` decimal(20,10) DEFAULT NULL,
  `recommended_monthly_cost` decimal(20,10) DEFAULT NULL,
  `gross_monthly_savings` decimal(20,10) DEFAULT NULL,
  `transition_cost` decimal(20,10) DEFAULT NULL,
  `estimated_retrieval_cost` decimal(20,10) DEFAULT NULL,
  `estimated_annual_net_savings` decimal(20,10) DEFAULT NULL,
  `decision` varchar(50) DEFAULT NULL,
  `reason` varchar(500) DEFAULT NULL,
  `approval_status` varchar(30) DEFAULT 'PENDING',
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`recommendation_id`),
  UNIQUE KEY `object_hash` (`object_hash`)
) ENGINE=InnoDB AUTO_INCREMENT=8 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `s3_object_dependencies`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `s3_object_dependencies` (
  `dependency_id` bigint NOT NULL AUTO_INCREMENT,
  `bucket_name` varchar(63) NOT NULL,
  `object_key` varchar(1024) NOT NULL,
  `dependency_name` varchar(150) NOT NULL,
  `dependency_type` varchar(50) NOT NULL,
  `is_active` tinyint(1) DEFAULT '1',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`dependency_id`)
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `s3_objects`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `s3_objects` (
  `object_id` bigint NOT NULL AUTO_INCREMENT,
  `bucket_name` varchar(63) NOT NULL,
  `object_key` text NOT NULL,
  `object_hash` binary(32) NOT NULL,
  `size_bytes` bigint NOT NULL,
  `storage_class` varchar(50) DEFAULT NULL,
  `last_modified` datetime DEFAULT NULL,
  `collected_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`object_id`),
  UNIQUE KEY `object_hash` (`object_hash`)
) ENGINE=InnoDB AUTO_INCREMENT=8 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `s3_pricing`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `s3_pricing` (
  `pricing_id` int NOT NULL AUTO_INCREMENT,
  `region` varchar(30) NOT NULL,
  `storage_class` varchar(50) NOT NULL,
  `price_per_gb` decimal(10,6) NOT NULL,
  `minimum_storage_days` int DEFAULT '0',
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `price_source` varchar(30) DEFAULT 'ILLUSTRATIVE',
  `effective_date` datetime DEFAULT NULL,
  `aws_sku` varchar(50) DEFAULT NULL,
  PRIMARY KEY (`pricing_id`),
  UNIQUE KEY `region` (`region`,`storage_class`)
) ENGINE=InnoDB AUTO_INCREMENT=17 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `s3_request_pricing`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `s3_request_pricing` (
  `request_id` int NOT NULL AUTO_INCREMENT,
  `region` varchar(30) NOT NULL,
  `request_group` varchar(100) NOT NULL,
  `operation` varchar(100) NOT NULL,
  `usage_type` varchar(150) NOT NULL,
  `price_per_request` decimal(18,10) NOT NULL,
  `price_per_1000` decimal(18,10) NOT NULL,
  `aws_sku` varchar(50) NOT NULL,
  `rate_code` varchar(100) NOT NULL,
  `effective_date` datetime DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`request_id`),
  UNIQUE KEY `region` (`region`,`rate_code`)
) ENGINE=InnoDB AUTO_INCREMENT=49 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `s3_request_usage`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `s3_request_usage` (
  `usage_id` bigint NOT NULL AUTO_INCREMENT,
  `bucket_name` varchar(63) NOT NULL,
  `folder` varchar(100) NOT NULL,
  `usage_date` date NOT NULL,
  `storage_class` varchar(50) NOT NULL,
  `get_requests` bigint DEFAULT '0',
  `put_requests` bigint DEFAULT '0',
  `list_requests` bigint DEFAULT '0',
  `copy_requests` bigint DEFAULT '0',
  `post_requests` bigint DEFAULT '0',
  `data_source` varchar(30) DEFAULT 'SIMULATED',
  PRIMARY KEY (`usage_id`),
  UNIQUE KEY `bucket_name` (`bucket_name`,`folder`,`usage_date`,`storage_class`,`data_source`)
) ENGINE=InnoDB AUTO_INCREMENT=301 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `s3_retention_policies`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `s3_retention_policies` (
  `policy_id` int NOT NULL AUTO_INCREMENT,
  `bucket_name` varchar(63) NOT NULL,
  `folder` varchar(100) NOT NULL,
  `retention_days` int NOT NULL,
  `business_critical` tinyint(1) DEFAULT '1',
  `deletion_allowed` tinyint(1) DEFAULT '0',
  `policy_description` varchar(255) DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`policy_id`),
  UNIQUE KEY `bucket_name` (`bucket_name`,`folder`)
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `s3_safe_recommendations`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `s3_safe_recommendations` (
  `recommendation_id` bigint NOT NULL AUTO_INCREMENT,
  `bucket_name` varchar(63) NOT NULL,
  `region` varchar(30) NOT NULL,
  `object_key` varchar(1024) NOT NULL,
  `object_hash` binary(32) NOT NULL,
  `content_hash` char(64) NOT NULL,
  `size_bytes` bigint NOT NULL,
  `age_days` int DEFAULT NULL,
  `retention_days` int DEFAULT NULL,
  `active_dependencies` int DEFAULT '0',
  `decision` varchar(50) NOT NULL,
  `reason` varchar(500) DEFAULT NULL,
  `potential_monthly_savings` decimal(20,10) DEFAULT NULL,
  `eligible_monthly_savings` decimal(20,10) DEFAULT NULL,
  `eligible_annual_savings` decimal(20,10) DEFAULT NULL,
  `approval_status` varchar(30) DEFAULT 'PENDING',
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`recommendation_id`),
  UNIQUE KEY `object_hash` (`object_hash`)
) ENGINE=InnoDB AUTO_INCREMENT=19 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `streaming_usage`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `streaming_usage` (
  `event_id` varchar(36) NOT NULL,
  `event_time` datetime(6) NOT NULL,
  `kind` varchar(8) NOT NULL,
  `units` double NOT NULL,
  `estimated_cost` double NOT NULL,
  `anomaly` tinyint(1) NOT NULL,
  `source` varchar(20) NOT NULL,
  PRIMARY KEY (`event_id`),
  KEY `ix_stream_time` (`event_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-11 22:07:33
