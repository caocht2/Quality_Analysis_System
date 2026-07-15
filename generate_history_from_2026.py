# generate_history_from_2026.py
import pymysql
import random
from datetime import datetime, timedelta
from config import DB_CONFIG

# ---------- 模拟数据参数 ----------
DAILY_RECORDS = 400                # 每天生成的记录数
START_DATE = datetime(2026, 1, 1, 0, 0, 0)

# 模拟数据池（与 data_simulator 保持一致）
PRODUCT_MODELS = ['Model-A', 'Model-B', 'Model-C', 'Model-D', 'Model-E']
STATIONS = ['ST-01', 'ST-02', 'ST-03', 'ST-04', 'ST-05', 'ST-06']
OPERATORS = ['张伟', '李娜', '王强', '刘芳', '陈静', '赵磊', '孙敏', '周杰', '吴昊', '徐丽']
EQUIPMENTS = ['EQ-1001', 'EQ-1002', 'EQ-1003', 'EQ-1004', 'EQ-1005', 'EQ-2001', 'EQ-2002', 'EQ-3001']
DEFECTS = ['划痕', '凹陷', '色差', '尺寸超差', '毛刺', '缺料', '裂纹', '装配不良']
SHIFTS = ['A', 'B', 'C']

def generate_inspection_record(check_time):
    """生成一条检测记录（时间由参数指定）"""
    model = random.choice(PRODUCT_MODELS)
    product_id = f'PRD-{random.randint(1, 99999):05d}'
    # 工单编号：时间戳 + 随机数，保证唯一
    wo = f'WO-{check_time.strftime("%Y%m%d%H%M%S")}-{random.randint(1000, 9999)}'
    shift = random.choice(SHIFTS)
    station = random.choice(STATIONS)
    operator = random.choice(OPERATORS)
    equip = random.choice(EQUIPMENTS)
    check_time_str = check_time.strftime('%Y-%m-%d %H:%M:%S')

    if random.random() < 0.9:
        good = random.randint(1, 100)
        bad = 0
        result = 'OK'
        defect = None
    else:
        good = random.randint(0, 50)
        bad = random.randint(1, 15)
        result = 'NG'
        defect = random.choice(DEFECTS)

    return (product_id, model, wo, shift, station, operator, equip,
            check_time_str, defect, result, good, bad)

def generate_process_params(wo, check_time, is_ng=False):
    """生成一条工艺参数记录（时间同检测时间）"""
    temp = round(random.uniform(180.0, 220.0), 2)
    press = round(random.uniform(0.8, 1.2), 2)
    spd = round(random.uniform(5.0, 10.0), 2)
    hum = round(random.uniform(40.0, 60.0), 2)

    if is_ng and random.random() < 0.3:
        param = random.choice(['temp', 'press', 'speed', 'hum'])
        if param == 'temp':
            temp += random.choice([-35, 35])
        elif param == 'press':
            press += random.choice([-0.5, 0.5])
        elif param == 'speed':
            spd += random.choice([-4, 4])
        else:
            hum += random.choice([-25, 25])

    record_time = check_time.strftime('%Y-%m-%d %H:%M:%S')
    return (wo, temp, press, spd, hum, record_time)

def main():
    conn = pymysql.connect(**DB_CONFIG)
    cursor = conn.cursor()

    # 1. 清空全部相关表（暂时关闭外键检查）
    print("正在清空数据...")
    cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
    # 删除所有相关表（用 TRUNCATE 更快，但需先删子表）
    tables_to_truncate = ['quality_predictions', 'process_parameter', 'mes_production_records']
    for table in tables_to_truncate:
        try:
            cursor.execute(f"TRUNCATE TABLE {table}")
        except pymysql.err.OperationalError:
            # 如果表不存在或无法 TRUNCATE，则用 DELETE
            cursor.execute(f"DELETE FROM {table}")
    cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
    conn.commit()
    print("数据已清空。")

    # 2. 计算需要生成的记录总数和时间步长
    end_date = datetime.now()
    total_seconds = (end_date - START_DATE).total_seconds()
    total_records = int((end_date - START_DATE).days * DAILY_RECORDS)  # 大约值
    if total_records <= 0:
        print("起始日期大于当前时间，无需生成。")
        return

    step_seconds = total_seconds / total_records  # 每条记录的时间间隔
    print(f"将生成约 {total_records} 条记录（每天 {DAILY_RECORDS} 条），时间间隔 {step_seconds:.1f} 秒...")

    # 3. 逐条生成并插入（批量提交以提升性能）
    batch_size = 500
    insp_batch = []
    proc_batch = []
    check_time = START_DATE

    for i in range(total_records):
        insp = generate_inspection_record(check_time)
        wo = insp[2]
        is_ng = insp[9] == 'NG'
        proc = generate_process_params(wo, check_time, is_ng)
        insp_batch.append(insp)
        proc_batch.append(proc)

        # 达到批量大小或最后一条时写入数据库
        if (i + 1) % batch_size == 0 or (i + 1) == total_records:
            insp_sql = """INSERT INTO mes_production_records
                          (产品编号, 产品型号, 工单编号, 班次, 工位, 操作员, 设备编号, 检测时间, 缺陷类别, 检测结果, 良品数量, 不良数量)
                          VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"""
            cursor.executemany(insp_sql, insp_batch)

            proc_sql = """INSERT INTO process_parameter
                          (工单编号, temperature, pressure, speed, humidity, 记录时间)
                          VALUES (%s, %s, %s, %s, %s, %s)"""
            cursor.executemany(proc_sql, proc_batch)

            conn.commit()
            print(f"进度：{i+1}/{total_records} ({(i+1)/total_records*100:.1f}%)，当前时间 {check_time.strftime('%Y-%m-%d %H:%M')}")
            insp_batch.clear()
            proc_batch.clear()

        # 时间递增
        check_time += timedelta(seconds=step_seconds)

    cursor.close()
    conn.close()
    print("历史数据生成完毕！")

if __name__ == '__main__':
    main()