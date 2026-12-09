-- EmoSense AI Database Schema
-- Database: emosense_db

CREATE DATABASE IF NOT EXISTS emosense_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE emosense_db;

-- Users Table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Analysis Results Table
CREATE TABLE IF NOT EXISTS analysis_results (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    original_text TEXT NOT NULL,
    processed_text TEXT NOT NULL,
    sentiment VARCHAR(50) NOT NULL,
    positive_score FLOAT NOT NULL DEFAULT 0.0,
    negative_score FLOAT NOT NULL DEFAULT 0.0,
    neutral_score FLOAT NOT NULL DEFAULT 0.0,
    compound_score FLOAT NOT NULL DEFAULT 0.0,
    primary_emotion VARCHAR(50) NOT NULL,
    emotion_scores JSON NOT NULL,
    recommendations JSON NOT NULL,
    analysis_metadata JSON NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_analysis_user FOREIGN KEY (user_id) 
        REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_analysis_user_id (user_id),
    INDEX idx_analysis_created_at (created_at),
    INDEX idx_analysis_sentiment (sentiment),
    INDEX idx_analysis_primary_emotion (primary_emotion)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Recommendation Feedback Table
CREATE TABLE IF NOT EXISTS recommendation_feedback (
    feedback_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    analysis_id INT NOT NULL,
    recommendation_id VARCHAR(100) NOT NULL,
    is_helpful BOOLEAN NOT NULL,
    rating TINYINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_feedback_user
        FOREIGN KEY (user_id)
        REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_feedback_analysis
        FOREIGN KEY (analysis_id)
        REFERENCES analysis_results(id) ON DELETE CASCADE,
    INDEX idx_feedback_user_id (user_id),
    INDEX idx_feedback_analysis_id (analysis_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Confidential Pilot Evaluation Responses
CREATE TABLE IF NOT EXISTS pilot_evaluation_responses (
    response_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    emotion_analysis_relevance TINYINT NOT NULL
        CHECK (emotion_analysis_relevance BETWEEN 1 AND 5),
    recommendation_relevance TINYINT NOT NULL
        CHECK (recommendation_relevance BETWEEN 1 AND 5),
    recommendation_understandability TINYINT NOT NULL
        CHECK (recommendation_understandability BETWEEN 1 AND 5),
    recommendation_practicality TINYINT NOT NULL
        CHECK (recommendation_practicality BETWEEN 1 AND 5),
    recommendation_would_use_again TINYINT NOT NULL
        CHECK (recommendation_would_use_again BETWEEN 1 AND 5),
    ease_of_use TINYINT NOT NULL
        CHECK (ease_of_use BETWEEN 1 AND 5),
    interface_experience TINYINT NOT NULL
        CHECK (interface_experience BETWEEN 1 AND 5),
    overall_satisfaction TINYINT NOT NULL
        CHECK (overall_satisfaction BETWEEN 1 AND 5),
    written_feedback TEXT NULL,
    suggestions TEXT NULL,
    consent_given BOOLEAN NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_pilot_evaluation_user
        FOREIGN KEY (user_id)
        REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_pilot_evaluation_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
