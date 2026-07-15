# analysis/operator_analysis.py
def operator_top10(clean_df):
    """操作员不良数量 TOP10"""
    op = clean_df.groupby('操作员').agg(
        总检次数=('检测结果', 'count'),
        不良数=('检测结果', lambda x: (x == 'NG').sum())
    ).reset_index()
    op['不良率'] = (op['不良数'] / op['总检次数'] * 100).round(2)
    top10 = op.sort_values('不良数', ascending=False).head(10).reset_index(drop=True)
    top10['排名'] = range(1, len(top10) + 1)
    return top10