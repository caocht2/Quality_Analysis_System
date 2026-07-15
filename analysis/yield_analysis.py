# analysis/yield_analysis.py
import pandas as pd

def daily_yield(clean_df):
    """每日良率统计"""
    df = clean_df.copy()
    df['日期'] = df['检测时间'].dt.date
    daily = df.groupby('日期').agg(
        总良品数=('良品数量','sum'),
        总不良数=('不良数量','sum')
    ).reset_index()
    daily['良率'] = (daily['总良品数'] / (daily['总良品数'] + daily['总不良数']) * 100).round(2)
    return daily

def weekly_yield(clean_df):
    """每周良率趋势"""
    weekly = clean_df.set_index('检测时间').resample('W').agg(
        总良品数=('良品数量','sum'),
        总不良数=('不良数量','sum')
    ).reset_index()
    weekly['良率'] = (weekly['总良品数'] / (weekly['总良品数'] + weekly['总不良数']) * 100).round(2)
    return weekly

def monthly_yield(clean_df):
    """月度良率"""
    monthly = clean_df.set_index('检测时间').resample('ME').agg(
        总良品数=('良品数量','sum'),
        总不良数=('不良数量','sum')
    ).reset_index()
    monthly['良率'] = (monthly['总良品数'] / (monthly['总良品数'] + monthly['总不良数']) * 100).round(2)
    return monthly

def product_quality_analysis(clean_df):
    """不同产品型号的良率与缺陷率"""
    prod = clean_df.groupby('产品型号').agg(
        总数=('检测结果','count'),
        OK数=('检测结果', lambda x: (x=='OK').sum()),
        NG数=('检测结果', lambda x: (x=='NG').sum())
    ).reset_index()
    prod['良率'] = (prod['OK数'] / prod['总数'] * 100).round(2)
    prod['缺陷率'] = (prod['NG数'] / prod['总数'] * 100).round(2)
    return prod.sort_values('良率', ascending=False)

def shift_analysis(clean_df):
    """班次质量对比"""
    shift = clean_df.groupby('班次').agg(
        总数=('检测结果','count'),
        OK数=('检测结果', lambda x: (x=='OK').sum()),
        NG数=('检测结果', lambda x: (x=='NG').sum())
    ).reset_index()
    shift['良率'] = (shift['OK数'] / shift['总数'] * 100).round(2)
    shift['缺陷率'] = (shift['NG数'] / shift['总数'] * 100).round(2)
    shift_map = {'A':'白班','B':'夜班','C':'周末班'}
    shift['班次名称'] = shift['班次'].map(shift_map)
    return shift