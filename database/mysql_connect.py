# database/mysql_connect.py
from sqlalchemy import create_engine
from config import DB_CONFIG

def get_engine():
    """创建并返回数据库引擎"""
    conn_str = (
        f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@"
        f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
        f"?charset={DB_CONFIG['charset']}"
    )
    engine = create_engine(conn_str)
    return engine