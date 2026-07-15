# data_simulator.py
import pymysql
import random
import time
from datetime import datetime
from config import DB_CONFIG

# ---------- 模拟参数 ----------
INSERT_INTERVAL = 1          # 每隔多少秒插入一批数据
BATCH_SIZE = 5               # 每次插入的工单数（每个工单对应一条检测记录和一条工艺参数）

# 模拟数据池
PRODUCT_MODELS = ['Model-A', 'Model-B', 'Model-C', 'Model-D', 'Model-E']
STATIONS = ['ST-01', 'ST-02', 'ST-03', 'ST-04', 'ST-05', 'ST-06']
OPERATORS = ['张伟', '李娜', '王强', '刘芳', '陈静', '赵磊', '孙敏', '周杰', '吴昊', '徐丽']
EQUIPMENTS = ['EQ-1001', 'EQ-1002', 'EQ-1003', 'EQ-1004', 'EQ-1005', 'EQ-2001', 'EQ-2002', 'EQ-3001']
DEFECTS = ['划痕', '凹陷', '色差', '尺寸超差', '毛刺', '缺料', '裂纹', '装配不良']
SHIFTS = ['A', 'B', 'C']

# ---------- 数据库连接 ----------
def get_connection():
    return pymysql.connect(
        host=DB_CONFIG['host'],
        port=DB_CONFIG['port'],
        user=DB_CONFIG['user'],
        password=DB_CONFIG['password'],
        database=DB_CONFIG['database'],
        charset='utf8mb4'
    )

# ---------- 生成检测记录 ----------
def generate_inspection_record():
    """生成一条模拟的检测记录，返回元组"""
    model = random.choice(PRODUCT_MODELS)
    product_id = f'PRD-{random.randint(1, 99999):05d}'
    # 工单编号全局唯一（用时间戳+随机数保证）
    wo = f'WO-{datetime.now().strftime("%Y%m%d%H%M%S")}-{random.randint(1000, 9999)}'
    shift = random.choice(SHIFTS)
    station = random.choice(STATIONS)
    operator = random.choice(OPERATORS)
    equip = random.choice(EQUIPMENTS)
    check_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # 良品/不良模拟（约 90% 良率）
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
            check_time, defect, result, good, bad)

# ---------- 生成工艺参数 ----------
def generate_process_params(wo, is_ng=False):
    """
    根据工单编号生成工艺参数，is_ng 用于模拟异常参数
    返回元组 (工单编号, temperature, pressure, speed, humidity, 记录时间)
    """
    # 正常范围
    temp = round(random.uniform(180.0, 220.0), 2)
    press = round(random.uniform(0.8, 1.2), 2)
    spd = round(random.uniform(5.0, 10.0), 2)
    hum = round(random.uniform(40.0, 60.0), 2)

    # 如果当前工单是 NG，有一定概率引入工艺参数异常
    if is_ng and random.random() < 0.3:
        param = random.choice(['temp', 'press', 'speed', 'hum'])
        if param == 'temp':
            temp += random.choice([-35, 35])
        elif param == 'press':
            press += random.choice([-0.5, 0.5])
        elif param == 'speed':
            spd += random.choice([-4, 4])
        else:  # humidity
            hum += random.choice([-25, 25])

    record_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    return (wo, temp, press, spd, hum, record_time)

# ---------- 主循环 ----------
def main():
    conn = get_connection()
    cursor = conn.cursor()
    print("实时数据模拟器已启动（同时写入检测记录和工艺参数）... 按 Ctrl+C 停止")

    try:
        while True:
            # 生成一批工单
            inspection_records = []
            process_params_list = []
            for _ in range(BATCH_SIZE):
                insp = generate_inspection_record()
                wo = insp[2]   # 工单编号在元组中的位置
                is_ng = insp[9] == 'NG'
                proc = generate_process_params(wo, is_ng)
                inspection_records.append(insp)
                process_params_list.append(proc)

            # 插入检测记录
            insp_sql = """INSERT INTO mes_production_records
                          (产品编号, 产品型号, 工单编号, 班次, 工位, 操作员, 设备编号, 检测时间, 缺陷类别, 检测结果, 良品数量, 不良数量)
                          VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"""
            cursor.executemany(insp_sql, inspection_records)

            # 插入工艺参数（紧接其后，确保外键不冲突）
            proc_sql = """INSERT INTO process_parameter
                          (工单编号, temperature, pressure, speed, humidity, 记录时间)
                          VALUES (%s, %s, %s, %s, %s, %s)"""
            cursor.executemany(proc_sql, process_params_list)

            conn.commit()
            print(f"{datetime.now().strftime('%H:%M:%S')} 插入 {BATCH_SIZE} 条检测记录 + 工艺参数")
            time.sleep(INSERT_INTERVAL)

    except KeyboardInterrupt:
        print("\n模拟器已停止")
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    main()