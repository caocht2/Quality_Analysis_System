# analysis/process_analysis.py
import pandas as pd
from sqlalchemy import create_engine
from config import DB_CONFIG
import pymysql


def get_engine():
    return create_engine(
        f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?charset={DB_CONFIG['charset']}")


def fetch_quality_with_params():
    """
    连接 mes_production_records 和 process_parameter，
    返回包含工艺参数和检测结果的 DataFrame
    """
    engine = get_engine()
    query = """
            SELECT m.*, p.temperature, p.pressure, p.speed, p.humidity
            FROM mes_production_records m
                     LEFT JOIN process_parameter p ON m.工单编号 = p.工单编号 \
            """
    return pd.read_sql(query, engine)


def process_impact_analysis(df):
    """
    分析工艺参数对良率的影响：
    - 将温度、压力等分箱统计不良率
    - 返回每个参数的分段统计表
    """
    # 以温度为例：将温度分为低/中/高三个区间
    bins = [150, 190, 210, 250]
    labels = ['低温(<190)', '中温(190-210)', '高温(>210)']
    df['温度段'] = pd.cut(df['temperature'], bins=bins, labels=labels)

    temp_analysis = df.groupby('温度段').agg(
        总数=('检测结果', 'count'),
        NG数=('检测结果', lambda x: (x == 'NG').sum())
    ).reset_index()
    temp_analysis['不良率'] = (temp_analysis['NG数'] / temp_analysis['总数'] * 100).round(2)

    # 同理可对压力、速度、湿度进行分析，此处略
    return temp_analysis