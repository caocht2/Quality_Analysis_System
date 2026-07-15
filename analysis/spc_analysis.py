# analysis/spc_analysis.py
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import os
from config import OUTPUT_DIR

# ---------- 中文字体支持 ----------
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei']
plt.rcParams['axes.unicode_minus'] = False

# 控制图常数表（子组大小 2~10）
A2_TABLE = {2: 1.880, 3: 1.023, 4: 0.729, 5: 0.577, 6: 0.483, 7: 0.419, 8: 0.373, 9: 0.337, 10: 0.308}
D3_TABLE = {2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 0.076, 8: 0.136, 9: 0.184, 10: 0.223}
D4_TABLE = {2: 3.267, 3: 2.574, 4: 2.282, 5: 2.114, 6: 2.004, 7: 1.924, 8: 1.864, 9: 1.816, 10: 1.777}


def compute_control_limits(data, subgroup_size=5):
    """
    计算 X-bar 和 R 控制图的控制限。
    data: 一维连续数据（例如温度列表）
    subgroup_size: 子组大小，默认 5
    :return: 包含子组统计量和控制限的字典
    """
    if len(data) < subgroup_size:
        raise ValueError(f"数据量 {len(data)} 小于子组大小 {subgroup_size}")
    # 按顺序分组（只取完整的子组）
    subgroups = [data[i:i + subgroup_size] for i in range(0, len(data), subgroup_size)
                 if len(data[i:i + subgroup_size]) == subgroup_size]
    if not subgroups:
        raise ValueError("没有完整的子组，请检查数据量或子组大小")

    means = [np.mean(sg) for sg in subgroups]
    ranges = [np.max(sg) - np.min(sg) for sg in subgroups]
    df = pd.DataFrame({'子组': range(1, len(subgroups) + 1), '均值': means, '极差': ranges})

    x_double_bar = np.mean(means)
    r_bar = np.mean(ranges)

    A2 = A2_TABLE.get(subgroup_size)
    D3 = D3_TABLE.get(subgroup_size)
    D4 = D4_TABLE.get(subgroup_size)
    if A2 is None:
        raise ValueError(f"子组大小 {subgroup_size} 不支持，仅支持 2~10")

    return {
        'subgroup_df': df,
        'x_cl': x_double_bar, 'x_ucl': x_double_bar + A2 * r_bar, 'x_lcl': x_double_bar - A2 * r_bar,
        'r_cl': r_bar, 'r_ucl': D4 * r_bar, 'r_lcl': D3 * r_bar,
        'subgroup_size': subgroup_size
    }


def draw_control_chart(limits, title='X-bar/R 控制图', save_path=None):
    """绘制 X-bar 图和 R 图并保存为图片"""
    if save_path is None:
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        save_path = os.path.join(OUTPUT_DIR, 'spc_chart.png')

    df = limits['subgroup_df']
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10))

    # X-bar 图
    ax1.plot(df['子组'], df['均值'], 'bo-', markersize=5)
    ax1.axhline(y=limits['x_cl'], color='green', linestyle='--', label=f"CL = {limits['x_cl']:.3f}")
    ax1.axhline(y=limits['x_ucl'], color='red', linestyle='--', label=f"UCL = {limits['x_ucl']:.3f}")
    ax1.axhline(y=limits['x_lcl'], color='red', linestyle='--', label=f"LCL = {limits['x_lcl']:.3f}")
    ax1.set_title('X-bar 控制图')
    ax1.set_ylabel('子组均值')
    ax1.legend(loc='best')
    ax1.grid(True, alpha=0.3)

    # R 图
    ax2.plot(df['子组'], df['极差'], 'ro-', markersize=5)
    ax2.axhline(y=limits['r_cl'], color='green', linestyle='--', label=f"CL = {limits['r_cl']:.3f}")
    ax2.axhline(y=limits['r_ucl'], color='red', linestyle='--', label=f"UCL = {limits['r_ucl']:.3f}")
    ax2.axhline(y=limits['r_lcl'], color='red', linestyle='--', label=f"LCL = {limits['r_lcl']:.3f}")
    ax2.set_title('R 控制图')
    ax2.set_xlabel('子组编号')
    ax2.set_ylabel('子组极差')
    ax2.legend(loc='best')
    ax2.grid(True, alpha=0.3)

    plt.suptitle(title, fontsize=16)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"[SPC] 控制图已保存至 {save_path}")
    return save_path


def spc_analysis_pipeline(clean_df, param_col='temperature', subgroup_size=5):
    """
    从 DataFrame 中提取工艺参数列，执行 SPC 分析，返回图片路径和 limits 字典。
    若数据不足或缺少列，返回 None。
    """
    if param_col not in clean_df.columns:
        print(f"[SPC] 数据中缺少列 '{param_col}'，无法分析")
        return None
    values = clean_df[param_col].dropna().values
    if len(values) < subgroup_size * 2:  # 至少两组
        print(f"[SPC] 有效数据量 ({len(values)}) 不足，至少需要 {subgroup_size*2} 个点")
        return None
    try:
        limits = compute_control_limits(values, subgroup_size)
        img_path = draw_control_chart(limits, title=f'{param_col} X-bar/R 控制图')
        return img_path, limits
    except Exception as e:
        print(f"[SPC] 分析失败: {e}")
        return None