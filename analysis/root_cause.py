# analysis/root_cause.py
import matplotlib
matplotlib.use('Agg')                     # 非交互式后端，避免 GUI 报错
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import os
import pandas as pd
from config import OUTPUT_DIR

# 缺陷类别 → 根因类别 映射表（可根据实际业务调整）
DEFECT_ROOT_CAUSE_MAP = {
    '划痕': '设备',
    '凹陷': '设备',
    '色差': '材料',
    '尺寸超差': '工艺',
    '毛刺': '工艺',
    '缺料': '材料',
    '裂纹': '材料',
    '装配不良': '人',
    '未知缺陷': '环境'       # 示例
}

import matplotlib.pyplot as plt

# ---------- 解决中文显示问题 ----------
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei']  # 优先使用黑体
plt.rcParams['axes.unicode_minus'] = False   # 解决负号 '-' 显示为方块的问题
# 关键：强制所有字体样式使用 normal 粗细，避免寻找 bold 变体
plt.rcParams['font.weight'] = 'normal'
plt.rcParams['axes.labelweight'] = 'normal'
plt.rcParams['figure.titleweight'] = 'normal'
# -------------------------------------

def assign_root_cause(defect_type):
    """返回缺陷对应的根因类别，未匹配的归为‘其他’"""
    return DEFECT_ROOT_CAUSE_MAP.get(defect_type, '其他')

def root_cause_summary(clean_df):
    """统计各根因类别的缺陷数量"""
    ng_df = clean_df[clean_df['检测结果'] == 'NG'].copy()
    if ng_df.empty:
        return None
    ng_df['根因'] = ng_df['缺陷类别'].apply(assign_root_cause)
    summary = ng_df['根因'].value_counts().reset_index()
    summary.columns = ['根因类别', '缺陷数量']
    summary['占比'] = (summary['缺陷数量'] / summary['缺陷数量'].sum() * 100).round(2)
    return summary

def draw_fishbone(summary, save_path):
    """
    根据统计数据绘制简单鱼骨图（主骨+分支）
    summary: DataFrame，包含‘根因类别’和‘缺陷数量’
    """
    if summary is None or summary.empty:
        print("[根因分析] 无缺陷数据，无法生成鱼骨图")
        return

    # 数据准备
    categories = summary['根因类别'].tolist()
    counts = summary['缺陷数量'].tolist()
    total = sum(counts)

    # 鱼骨图布局参数
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.set_xlim(-2, 12)
    ax.set_ylim(-6, 6)
    ax.axis('off')

    # 绘制主骨（水平线）
    ax.plot([0, 10], [0, 0], 'k-', linewidth=3, solid_capstyle='round')

    # 鱼头（缺陷名称）
    ax.annotate('缺陷', xy=(10, 0), xytext=(10.5, 0),
                fontsize=18, color='red', weight='normal',
                ha='left', va='center',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='lightcoral', alpha=0.8))

    # 分支位置：均匀分布在主骨上下方
    n = len(categories)
    angles = np.linspace(40, 140, n)     # 角度（度），控制上下分布
    y_positions = np.tan(np.deg2rad(angles - 90)) * 5   # 映射到y坐标

    # 颜色列表
    colors = ['#3498db', '#e67e22', '#2ecc71', '#9b59b6', '#f1c40f']

    for i, (cat, count) in enumerate(zip(categories, counts)):
        y = y_positions[i]
        color = colors[i % len(colors)]
        # 分支线（从主骨某点延伸到分支点）
        branch_x = 3 + i * 1.2          # 分支起点x坐标，适当分散
        ax.plot([branch_x, branch_x + 1.5], [0, y], color=color, linewidth=2)
        # 分支节点圆点
        ax.plot(branch_x + 1.5, y, 'o', color=color, markersize=10)
        # 根因标签
        ax.text(branch_x + 1.7, y, f'{cat}\n({count}次, {count/total*100:.1f}%)',
                fontsize=10, color='black', va='center', ha='left',
                bbox=dict(facecolor='white', alpha=0.7, edgecolor='gray'))

    # 添加标题
    plt.title('缺陷根因鱼骨图分析', fontsize=16, weight='normal', pad=20)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"[根因分析] 鱼骨图已保存至 {save_path}")