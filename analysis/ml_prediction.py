# analysis/ml_prediction.py
import pandas as pd
import numpy as np
import joblib
import os
from datetime import datetime, timedelta
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.metrics import classification_report, accuracy_score
from config import OUTPUT_DIR
from database.mysql_connect import get_engine

# ---------- 数据准备 ----------
def load_training_data():
    from analysis.process_analysis import fetch_quality_with_params
    df = fetch_quality_with_params()
    if df.empty:
        return None
    required_cols = ['temperature','pressure','speed','humidity','设备编号','检测结果']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"缺少关键列: {col}")
    df = df.dropna(subset=required_cols)
    df['label'] = df['检测结果'].map({'OK':0,'NG':1})
    return df

def preprocess_data(df, label_enc=None, scaler=None, fit=True):
    if fit or label_enc is None:
        label_enc = LabelEncoder()
        df['设备编码'] = label_enc.fit_transform(df['设备编号'])
    else:
        df['设备编码'] = label_enc.transform(df['设备编号'])
    num_cols = ['temperature','pressure','speed','humidity']
    X_num = df[num_cols].values
    X_cat = df[['设备编码']].values.astype(float)
    if fit or scaler is None:
        scaler = StandardScaler()
        X_num_scaled = scaler.fit_transform(X_num)
    else:
        X_num_scaled = scaler.transform(X_num)
    X = np.hstack([X_num_scaled, X_cat])
    y = df['label'].values
    return X, y, label_enc, scaler

# ---------- 训练 ----------
def train_random_forest(X, y):
    unique_labels = np.unique(y)
    if len(unique_labels) < 2:
        print("[ML] 警告：训练数据仅含单一类别，无法训练。")
        return None, None, None, None
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y)
    model = RandomForestClassifier(n_estimators=100, random_state=42, class_weight='balanced')
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print(f"\nRandom Forest 准确率: {acc:.4f}")
    print(classification_report(y_test, y_pred, target_names=['OK','NG'], zero_division=0))
    return model, acc, X_train, y_train

def save_model_and_preprocessors(model, label_enc, scaler):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    joblib.dump(model, os.path.join(OUTPUT_DIR, 'quality_model.pkl'))
    joblib.dump(label_enc, os.path.join(OUTPUT_DIR, 'label_encoder.pkl'))
    joblib.dump(scaler, os.path.join(OUTPUT_DIR, 'scaler.pkl'))
    with open(os.path.join(OUTPUT_DIR, 'model_info.txt'), 'w', encoding='utf-8') as f:
        f.write(f"模型类型: Random Forest\n保存时间: {datetime.now()}\n")
    print(f"[ML] 模型已保存至 {OUTPUT_DIR}")

def load_model_and_preprocessors():
    model = joblib.load(os.path.join(OUTPUT_DIR, 'quality_model.pkl'))
    label_enc = joblib.load(os.path.join(OUTPUT_DIR, 'label_encoder.pkl'))
    scaler = joblib.load(os.path.join(OUTPUT_DIR, 'scaler.pkl'))
    return model, label_enc, scaler

def train_and_save_model():
    df = load_training_data()
    if df is None or df.empty:
        print("[ML] 无训练数据。")
        return None
    X, y, label_enc, scaler = preprocess_data(df)
    model, acc, _, _ = train_random_forest(X, y)
    if model is None:
        print("[ML] 模型未保存。")
        return None
    save_model_and_preprocessors(model, label_enc, scaler)
    return model, label_enc, scaler

# ---------- 单条预测 ----------
def predict_single(sample_dict):
    model, label_enc, scaler = load_model_and_preprocessors()
    df = pd.DataFrame([sample_dict])
    try:
        dev_code = label_enc.transform(df['设备编号'])[0]
    except ValueError:
        dev_code = -1
    num_cols = ['temperature','pressure','speed','humidity']
    num_vals = df[num_cols].values.astype(float)
    num_scaled = scaler.transform(num_vals)
    X = np.hstack([num_scaled, [[dev_code]]])
    proba = model.predict_proba(X)[0]
    pred = model.predict(X)[0]
    result = 'OK' if pred == 0 else 'NG'
    return result, proba[1]

# ---------- 批量预测 ----------
def predict_batch(df):
    """
    对包含工艺参数的 DataFrame 进行批量预测，返回增加预测结果的新 DataFrame
    必需列: 工单编号, temperature, pressure, speed, humidity, 设备编号
    """
    if not os.path.exists(os.path.join(OUTPUT_DIR, 'quality_model.pkl')):
        print("[预测] 模型文件不存在，无法批量预测")
        return None
    model, label_enc, scaler = load_model_and_preprocessors()
    df = df.copy()
    if '工单编号' not in df.columns:
        raise ValueError("缺少工单编号列")
    # 设备编码
    try:
        df['设备编码'] = label_enc.transform(df['设备编号'])
    except ValueError:   # 未知设备设为 -1
        df['设备编码'] = -1
    num_cols = ['temperature','pressure','speed','humidity']
    X_num = df[num_cols].values.astype(float)
    X_num_scaled = scaler.transform(X_num)
    X_cat = df[['设备编码']].values.astype(float)
    X = np.hstack([X_num_scaled, X_cat])
    probas = model.predict_proba(X)
    predictions = model.predict(X)
    df['预测结果'] = ['OK' if p==0 else 'NG' for p in predictions]
    df['ng概率'] = probas[:,1]
    return df

# ---------- 预测结果写入数据库 ----------
def save_predictions_to_db(pred_df):
    """将预测结果写入 quality_predictions 表，忽略重复工单"""
    engine = get_engine()
    # 确保表存在（首次运行时自动创建）
    create_sql = """
    CREATE TABLE IF NOT EXISTS quality_predictions (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        工单编号 VARCHAR(30) NOT NULL,
        temperature DECIMAL(6,2), pressure DECIMAL(6,2),
        speed DECIMAL(6,2), humidity DECIMAL(6,2),
        设备编号 VARCHAR(20), 预测结果 VARCHAR(4),
        ng概率 DECIMAL(6,4), 预测时间 DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uk_工单编号 (工单编号)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """
    with engine.connect() as conn:
        conn.exec_driver_sql(create_sql)
    insert_sql = """
    INSERT INTO quality_predictions (工单编号,temperature,pressure,speed,humidity,设备编号,预测结果,ng概率,预测时间)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE 预测结果=VALUES(预测结果), ng概率=VALUES(ng概率), 预测时间=VALUES(预测时间)
    """
    records = []
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    for _, row in pred_df.iterrows():
        records.append((
            row['工单编号'], row['temperature'], row['pressure'],
            row['speed'], row['humidity'], row['设备编号'],
            row['预测结果'], float(row['ng概率']), now
        ))
    with engine.connect() as conn:
        for rec in records:
            conn.exec_driver_sql(insert_sql, parameters=rec)
    print(f"[预测] 已将 {len(records)} 条预测结果写入数据库")

# ---------- 预测统计（最近N小时） ----------
def get_prediction_summary(hours=1):
    """从数据库读取最近N小时的预测统计，返回 dict"""
    engine = get_engine()
    since = datetime.now() - timedelta(hours=hours)
    query = f"""
        SELECT COUNT(*) as total,
               SUM(CASE WHEN 预测结果='NG' THEN 1 ELSE 0 END) as ng_count,
               AVG(ng概率) as avg_prob
        FROM quality_predictions
        WHERE 预测时间 >= '{since.strftime('%Y-%m-%d %H:%M:%S')}'
    """
    df = pd.read_sql(query, engine)
    if df.empty or df.iloc[0]['total'] == 0:
        return {'total':0, 'ng_count':0, 'ng_ratio':0, 'avg_prob':0}
    row = df.iloc[0]
    ng_ratio = (row['ng_count'] / row['total'] * 100) if row['total'] > 0 else 0
    return {
        'total': int(row['total']),
        'ng_count': int(row['ng_count']),
        'ng_ratio': round(ng_ratio, 2),
        'avg_prob': round(row['avg_prob']*100, 2)
    }