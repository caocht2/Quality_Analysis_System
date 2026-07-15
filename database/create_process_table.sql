CREATE TABLE IF NOT EXISTS process_parameter (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    工单编号        VARCHAR(20) NOT NULL,
    temperature     DECIMAL(6,2),
    pressure        DECIMAL(6,2),
    speed           DECIMAL(6,2),
    humidity        DECIMAL(6,2),
    记录时间        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (工单编号) REFERENCES mes_production_records(工单编号) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
