# analysis/station_analysis.py
import pandas as pd

def station_quality(clean_df):
    """工位质量统计：良率、缺陷率"""
    station = clean_df.groupby('工位').agg(
        总数=('检测结果', 'count'),
        OK数=('检测结果', lambda x: (x == 'OK').sum()),
        NG数=('检测结果', lambda x: (x == 'NG').sum())
    ).reset_index()
    station['良率'] = (station['OK数'] / station['总数'] * 100).round(2)
    station['缺陷率'] = (station['NG数'] / station['总数'] * 100).round(2)
    return station.sort_values('良率')