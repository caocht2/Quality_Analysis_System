# main.py
"""
制造质量数据自动化分析平台 - 主入口
功能：数据提取、清洗、Excel报告生成、ML模型训练、实时监控
"""

import sys
import os
import time
import threading
from datetime import datetime

# 添加项目根目录到 Python 路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import DATA_DIR, OUTPUT_DIR
from database.mysql_connect import get_engine
from data_process.cleaning import clean_production_data
from report.excel_report import generate_excel_report
from monitoring.realtime_monitor import start_realtime_monitor
from analysis.ml_prediction import train_and_save_model

import pandas as pd


def main():
    """主流程：提取 → 清洗 → 报告 → 模型训练 → 实时监控"""

    # 1. 创建输出目录
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("=" * 55)
    print("  制造质量数据自动化分析平台")
    print("=" * 55)

    # 2. 连接数据库并提取全量历史数据（用于生成报告）
    engine = get_engine()
    query = "SELECT * FROM mes_production_records"
    try:
        raw_df = pd.read_sql(query, engine)
        print(f"[提取] 从数据库读取 {len(raw_df)} 条历史记录")
    except Exception as e:
        print(f"[错误] 数据库连接或查询失败: {e}")
        return

    # 可选：保存原始数据快照
    raw_df.to_csv(os.path.join(DATA_DIR, 'raw_data.csv'), index=False, encoding='utf-8-sig')

    # 3. 数据清洗
    clean_df = clean_production_data(raw_df)
    clean_df.to_csv(os.path.join(DATA_DIR, 'processed_data.csv'), index=False, encoding='utf-8-sig')

    # 4. 生成 Excel 分析报告（包含 Dashboard、各维度图表、鱼骨图等）
    today_str = datetime.now().strftime('%Y%m%d')
    report_path = os.path.join(OUTPUT_DIR, f'每日质量分析报告_{today_str}.xlsx')
    generate_excel_report(clean_df, report_path)
    print(f"[报告] 静态 Excel 报告已生成: {report_path}")

    # 5. 检查并训练机器学习模型（仅当模型文件不存在且数据充足时）
    model_path = os.path.join(OUTPUT_DIR, 'quality_model.pkl')
    if not os.path.exists(model_path):
        print("[ML] 未找到质量预测模型，将使用历史数据自动训练...")
        try:
            # 需要足够的数据（至少几百条）才能训练
            if len(clean_df) > 500:
                train_and_save_model()
                print("[ML] 模型训练完成并已保存。")
            else:
                print("[ML] 历史数据不足（<500条），跳过模型训练。")
        except Exception as e:
            print(f"[ML] 模型训练失败: {e}")
    else:
        print("[ML] 质量预测模型已存在，跳过训练。")

    # 6. 启动后台实时质量监控（每10秒检查一次，含机器学习预测）
    monitor_thread = threading.Thread(target=start_realtime_monitor, daemon=True)
    monitor_thread.start()
    print("[监控] 实时质量监控已启动（每10秒扫描，发现异常自动报警）")

    # 7. 保持主线程运行，直到用户中断
    print("\n系统运行中，按 Ctrl+C 可安全退出。\n")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n程序已安全退出。")


if __name__ == '__main__':
    main()