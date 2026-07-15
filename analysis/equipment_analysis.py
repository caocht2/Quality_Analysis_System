# analysis/equipment_analysis.py
def equipment_top10(clean_df):
    """设备不良数量TOP10"""
    equip = clean_df.groupby('设备编号').agg(
        检测次数=('设备编号','count'),
        NG数=('检测结果', lambda x: (x=='NG').sum())
    ).reset_index()
    equip['不良率'] = (equip['NG数'] / equip['检测次数'] * 100).round(2)
    top10 = equip.sort_values('NG数', ascending=False).head(10).reset_index(drop=True)
    top10['排名'] = range(1, len(top10)+1)
    return top10