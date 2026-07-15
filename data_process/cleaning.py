# data_process/cleaning.py
import pandas as pd
import numpy as np

def clean_production_data(df):
    """
    对MES生产检测数据执行标准化清洗
    返回清洗后的DataFrame
    """
    df_clean = df.copy()
    initial = len(df_clean)

    # 1. 按工单编号去重（保留第一条）
    df_clean = df_clean.drop_duplicates(subset='工单编号', keep='first')

    # 2. 缺失值处理
    ng_mask = df_clean['检测结果'] == 'NG'
    # NG但缺陷类别为空 → 填充“未知缺陷”
    df_clean.loc[ng_mask & df_clean['缺陷类别'].isna(), '缺陷类别'] = '未知缺陷'
    # 删除关键字段缺失的行
    df_clean = df_clean.dropna(subset=['产品编号', '工单编号', '检测时间'])

    # 3. 日期格式统一
    df_clean['检测时间'] = pd.to_datetime(df_clean['检测时间'], errors='coerce')
    df_clean = df_clean.dropna(subset=['检测时间'])

    # 4. 数据类型转换
    df_clean['良品数量'] = df_clean['良品数量'].fillna(0).astype(int)
    df_clean['不良数量'] = df_clean['不良数量'].fillna(0).astype(int)
    for col in ['检测结果', '班次', '工位', '产品型号']:
        df_clean[col] = df_clean[col].astype('category')

    # 5. 字符串规范化（去空格）
    str_cols = ['产品编号', '产品型号', '工单编号', '操作员', '设备编号', '缺陷类别']
    for col in str_cols:
        if col in df_clean.columns:
            df_clean[col] = df_clean[col].astype(str).str.strip()
            df_clean[col] = df_clean[col].replace('nan', np.nan)
    df_clean['班次'] = df_clean['班次'].str.upper()

    df_clean = df_clean.reset_index(drop=True)
    print(f'[清洗] 完成，有效记录数: {len(df_clean)} (原始: {initial})')
    return df_clean