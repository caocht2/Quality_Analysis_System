# monitoring/realtime_monitor.py
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import time
import schedule
import os
from database.mysql_connect import get_engine
from config import OUTPUT_DIR

# ---------- 日志配置 ----------
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler('monitor_realtime.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ---------- 报警阈值 ----------
YIELD_THRESHOLD = 92.0  # 整体良率低于此值报警
EQUIP_DEFECT_RATE_THRESHOLD = 8.0  # 单台设备不良率高于此值报警
CHECK_WINDOW_MINUTES = 2  # 每次检查最近多少分钟的数据

# ---------- 机器学习预测开关 ----------
ML_PREDICTION_ENABLED = True  # 是否启用模型预测报警
PREDICTION_PROB_THRESHOLD = 0.6  # 预测为NG的概率阈值，超过此值才报警


# ---------- 数据获取（包含工艺参数） ----------
def fetch_recent_data_with_params(minutes=CHECK_WINDOW_MINUTES):
    """
    从数据库读取最近 N 分钟的生产记录，并关联工艺参数
    返回包含工艺参数的 DataFrame
    """
    engine = get_engine()
    since = datetime.now() - timedelta(minutes=minutes)
    query = f"""
        SELECT m.*, p.temperature, p.pressure, p.speed, p.humidity
        FROM mes_production_records m
        LEFT JOIN process_parameter p ON m.工单编号 = p.工单编号
        WHERE m.检测时间 >= '{since.strftime('%Y-%m-%d %H:%M:%S')}'
    """
    try:
        df = pd.read_sql(query, engine)
        return df
    except Exception as e:
        logger.error(f"数据库查询失败: {e}")
        return pd.DataFrame()


# ---------- 分析与报警（含预测） ----------
def analyze_and_alert(df):
    """分析数据并触发报警，同时进行机器学习不良预测"""
    if df.empty:
        logger.info("最近无新数据，跳过分析")
        return

    # 1. 整体良率
    total_good = df['良品数量'].sum()
    total_bad = df['不良数量'].sum()
    total = total_good + total_bad
    yield_rate = (total_good / total * 100) if total > 0 else 0
    logger.info(f"实时良率: {yield_rate:.2f}% | 检测记录数: {len(df)}")

    if yield_rate < YIELD_THRESHOLD:
        logger.warning(f"🚨 整体良率报警！当前 {yield_rate:.2f}% < 阈值 {YIELD_THRESHOLD}%")

    # 2. 设备不良率分析
    equip_group = df.groupby('设备编号').agg(
        检测次数=('设备编号', 'count'),
        NG数=('检测结果', lambda x: (x == 'NG').sum())
    ).reset_index()
    equip_group['不良率'] = (equip_group['NG数'] / equip_group['检测次数'] * 100).round(2)

    abnormal_equips = equip_group[equip_group['不良率'] > EQUIP_DEFECT_RATE_THRESHOLD]
    if not abnormal_equips.empty:
        logger.warning(f"🚨 设备异常报警（不良率 > {EQUIP_DEFECT_RATE_THRESHOLD}%）:")
        for _, row in abnormal_equips.iterrows():
            logger.warning(f"    {row['设备编号']}: 不良率 {row['不良率']}% "
                           f"(检测 {row['检测次数']} 次, NG {row['NG数']} 次)")

    # 3. 机器学习预测（如果模型文件存在且开关开启）
    if ML_PREDICTION_ENABLED and os.path.exists(os.path.join(OUTPUT_DIR, 'quality_model.pkl')):
        try:
            # 动态导入预测函数（避免循环依赖）
            from analysis.ml_prediction import predict_single

            # 过滤出有完整工艺参数的行
            valid = df.dropna(subset=['temperature', 'pressure', 'speed', 'humidity', '设备编号'])
            if not valid.empty:
                # 对最近一条记录进行预测
                latest = valid.iloc[-1]
                sample = {
                    'temperature': latest['temperature'],
                    'pressure': latest['pressure'],
                    'speed': latest['speed'],
                    'humidity': latest['humidity'],
                    '设备编号': latest['设备编号']
                }
                pred, prob = predict_single(sample)
                if pred == 'NG' and prob >= PREDICTION_PROB_THRESHOLD:
                    logger.warning(f"🤖 模型预测预警：下一条产品有 {prob * 100:.1f}% 概率为 NG，"
                                   f"工艺参数：温度{latest['temperature']:.1f}，压力{latest['pressure']:.2f}，"
                                   f"速度{latest['speed']:.1f}，湿度{latest['humidity']:.1f}")
        except Exception as e:
            logger.error(f"模型预测失败: {e}")

# 在发出预测警告后，将预测结果写入数据库（可选）
try:
    from analysis.ml_prediction import save_predictions_to_db
    pred_row = pd.DataFrame([{**sample, '工单编号': latest.get('工单编号', 'unknown'),
                               '预测结果': pred, 'ng概率': prob}])
    save_predictions_to_db(pred_row)
except Exception as e:
    logger.error(f"写入预测结果失败: {e}")

# ---------- 单次监控任务 ----------
def monitor_job():
    """执行一次实时检查"""
    logger.info("--- 实时质量检查 ---")
    recent_df = fetch_recent_data_with_params(minutes=CHECK_WINDOW_MINUTES)
    analyze_and_alert(recent_df)


# ---------- 后台监控启动函数（供 main.py 调用） ----------
def start_realtime_monitor():
    """启动定时监控循环（每10秒检查一次）"""
    # 立即执行一次
    monitor_job()
    # 每10秒重复执行
    schedule.every(10).seconds.do(monitor_job)
    while True:
        schedule.run_pending()
        time.sleep(1)


# ---------- 独立运行入口 ----------
if __name__ == '__main__':
    print("启动实时质量监控（每10秒检查一次，含机器学习预测，Ctrl+C 停止）")
    try:
        start_realtime_monitor()
    except KeyboardInterrupt:
        print("\n监控已停止")