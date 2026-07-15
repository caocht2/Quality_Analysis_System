# analysis/defect_analysis.py
def defect_pareto(clean_df):
    """缺陷类别帕累托分析（返回DataFrame）"""
    defects = clean_df[clean_df['检测结果'] == 'NG'].copy()
    if defects.empty:
        return None
    counts = defects['缺陷类别'].value_counts().reset_index()
    counts.columns = ['缺陷类型', '数量']
    counts['占比'] = (counts['数量'] / counts['数量'].sum() * 100).round(2)
    counts['累计占比'] = counts['占比'].cumsum()
    return counts.sort_values('数量', ascending=False)

# analysis/defect_analysis.py 中增加缺陷趋势函数
def defect_trend(clean_df, top_n=5):
    """主要缺陷类型按日统计趋势（取前top_n种缺陷）"""
    ng_df = clean_df[clean_df['检测结果'] == 'NG'].copy()
    if ng_df.empty:
        return None
    # 获取前top_n种缺陷
    top_defects = ng_df['缺陷类别'].value_counts().head(top_n).index.tolist()
    ng_df['日期'] = ng_df['检测时间'].dt.date
    # 按日期和缺陷类别汇总数量
    trend = ng_df[ng_df['缺陷类别'].isin(top_defects)].groupby(['日期', '缺陷类别']).size().unstack(fill_value=0)
    trend = trend.reset_index()
    trend.columns.name = None
    return trend
