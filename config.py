# config.py
import os
from dotenv import load_dotenv

load_dotenv()  # 从 .env 文件读取环境变量（可选）

DB_CONFIG = {
    'host': os.getenv('MYSQL_HOST', 'localhost'),
    'port': int(os.getenv('MYSQL_PORT', 3306)),
    'user': os.getenv('MYSQL_USER', 'root'),
    'password': os.getenv('MYSQL_PASSWORD', 'your_password'),  # 密码
    'database': os.getenv('MYSQL_DATABASE', 'your_database'),  # 数据库名
    'charset': 'utf8mb4'
}

# 输出目录
DATA_DIR = 'data'
OUTPUT_DIR = 'output'