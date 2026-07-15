CREATE TABLE IF NOT EXISTS quality_predictions (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    工单编号        VARCHAR(30)  NOT NULL,
    temperature     DECIMAL(6,2) NOT NULL,
    pressure        DECIMAL(6,2) NOT NULL,
    speed           DECIMAL(6,2) NOT NULL,
    humidity        DECIMAL(6,2) NOT NULL,
    设备编号        VARCHAR(20)  NOT NULL,
    预测结果        VARCHAR(4)   NOT NULL COMMENT 'OK 或 NG',
    ng概率          DECIMAL(6,4) NOT NULL COMMENT '预测为NG的概率',
    预测时间        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_工单编号 (工单编号)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='质量预测结果表';