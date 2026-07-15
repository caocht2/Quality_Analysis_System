# report/excel_report.py
import os
import datetime
import pandas as pd
import numpy as np
from openpyxl import Workbook
from openpyxl.chart import LineChart, BarChart, PieChart, Reference
from openpyxl.drawing.image import Image as OpenpyxlImage
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

from config import OUTPUT_DIR
from analysis.yield_analysis import (
    daily_yield, product_quality_analysis, shift_analysis, monthly_yield
)
from analysis.equipment_analysis import equipment_top10
from analysis.defect_analysis import defect_pareto, defect_trend
from analysis.station_analysis import station_quality
from analysis.operator_analysis import operator_top10
from analysis.root_cause import root_cause_summary, draw_fishbone
from analysis.process_analysis import fetch_quality_with_params, process_impact_analysis
from analysis.spc_analysis import spc_analysis_pipeline
from analysis.ml_prediction import predict_batch, save_predictions_to_db, get_prediction_summary


# ================== 工具函数 ==================
def _style_workbook(ws, num_cols):
    header_fill = PatternFill(start_color='B4C6E7', end_color='B4C6E7', fill_type='solid')
    header_font = Font(bold=True, size=11)
    thin_border = Border(left=Side(style='thin'), right=Side(style='thin'),
                         top=Side(style='thin'), bottom=Side(style='thin'))
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = thin_border
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=num_cols):
        for cell in row:
            cell.border = thin_border
    for col in range(1, num_cols + 1):
        max_len = 0
        for row in range(1, ws.max_row + 1):
            val = ws.cell(row=row, column=col).value
            if val:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[get_column_letter(col)].width = min(max_len + 4, 40)
    ws.freeze_panes = 'A2'


def _add_dataframe_to_sheet(ws, df):
    for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=True), 1):
        for c_idx, value in enumerate(row, 1):
            ws.cell(row=r_idx, column=c_idx, value=value)
    _style_workbook(ws, len(df.columns))
    return len(df) + 1


def _add_dataframe_to_sheet_at(ws, df, start_row=1):
    for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=True), start_row):
        for c_idx, value in enumerate(row, 1):
            ws.cell(row=r_idx, column=c_idx, value=value)
    header_row = start_row
    for col in range(1, len(df.columns) + 1):
        cell = ws.cell(row=header_row, column=col)
        cell.fill = PatternFill(start_color='B4C6E7', end_color='B4C6E7', fill_type='solid')
        cell.font = Font(bold=True, size=11)
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = Border(left=Side(style='thin'), right=Side(style='thin'),
                             top=Side(style='thin'), bottom=Side(style='thin'))
    for row in ws.iter_rows(min_row=header_row + 1, max_row=ws.max_row, max_col=len(df.columns)):
        for cell in row:
            cell.border = Border(left=Side(style='thin'), right=Side(style='thin'),
                                 top=Side(style='thin'), bottom=Side(style='thin'))
    for col in range(1, len(df.columns) + 1):
        max_len = 0
        for row in range(header_row, ws.max_row + 1):
            val = ws.cell(row=row, column=col).value
            if val:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[get_column_letter(col)].width = min(max_len + 4, 40)
    ws.freeze_panes = f'A{header_row + 1}'


def safe_save(wb, filename):
    base, ext = os.path.splitext(filename)
    attempt = 0
    while True:
        try:
            save_name = filename if attempt == 0 else f"{base}_{attempt:02d}{ext}"
            wb.save(save_name)
            print(f'[报告] Excel报告已生成: {save_name}')
            break
        except PermissionError:
            attempt += 1
            if attempt > 10:
                raise Exception("无法保存文件，请关闭所有Excel后重试。")


# ================== 主报告生成函数 ==================
def generate_excel_report(clean_df, filename=None):
    if filename is None:
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        filename = os.path.join(OUTPUT_DIR, '每日质量分析报告.xlsx')

    wb = Workbook()

    # ---------- 预先获取工艺参数全量数据（供 SPC、工艺影响、预测使用）----------
    full_df = None
    pred_ok_count = 0
    pred_ng_count = 0
    try:
        full_df = fetch_quality_with_params()
    except Exception:
        pass

    # ---------- 概览 ----------
    ws_overview = wb.create_sheet('概览')
    overview_data = pd.DataFrame({
        '指标': ['总记录数', '合格数', '不良数', '整体良率'],
        '数值': [len(clean_df), (clean_df['检测结果'] == 'OK').sum(),
                (clean_df['检测结果'] == 'NG').sum(),
                f"{(clean_df['检测结果'] == 'OK').sum() / len(clean_df) * 100:.2f}%"]
    })
    _add_dataframe_to_sheet(ws_overview, overview_data)

    # ---------- 每日良率趋势 ----------
    daily_df = daily_yield(clean_df)
    ws_daily = wb.create_sheet('每日良率趋势')
    _add_dataframe_to_sheet(ws_daily, daily_df)
    chart = LineChart()
    chart.title = "每日良率趋势"
    chart.y_axis.title = "良率 (%)"
    data_ref = Reference(ws_daily, min_col=4, max_col=4, min_row=1, max_row=len(daily_df) + 1)
    cats_ref = Reference(ws_daily, min_col=1, max_col=1, min_row=2, max_row=len(daily_df) + 1)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.width = 22; chart.height = 12
    ws_daily.add_chart(chart, "F2")

    # ---------- 产品良率对比 ----------
    prod_df = product_quality_analysis(clean_df)
    ws_prod = wb.create_sheet('产品良率对比')
    _add_dataframe_to_sheet(ws_prod, prod_df)
    chart = BarChart()
    chart.type = "col"
    chart.title = "产品良率对比"
    data_ref = Reference(ws_prod, min_col=5, max_col=5, min_row=1, max_row=len(prod_df) + 1)
    cats_ref = Reference(ws_prod, min_col=1, max_col=1, min_row=2, max_row=len(prod_df) + 1)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.width = 20; chart.height = 12
    ws_prod.add_chart(chart, "G2")

    # ---------- 设备不良排名 ----------
    equip_df = equipment_top10(clean_df)
    ws_equip = wb.create_sheet('设备不良排名')
    _add_dataframe_to_sheet(ws_equip, equip_df)
    chart = BarChart()
    chart.type = "col"
    chart.title = "设备不良数量 TOP10"
    data_ref = Reference(ws_equip, min_col=3, max_col=3, min_row=1, max_row=len(equip_df) + 1)
    cats_ref = Reference(ws_equip, min_col=1, max_col=1, min_row=2, max_row=len(equip_df) + 1)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.width = 20; chart.height = 12
    ws_equip.add_chart(chart, "E2")

    # ---------- 班次良率对比 ----------
    shift_df = shift_analysis(clean_df)
    ws_shift = wb.create_sheet('班次良率对比')
    _add_dataframe_to_sheet(ws_shift, shift_df[['班次名称', '总数', 'OK数', 'NG数', '良率', '缺陷率']])
    chart = BarChart()
    chart.type = "col"
    chart.title = "各班次良率对比"
    data_ref = Reference(ws_shift, min_col=5, max_col=5, min_row=1, max_row=len(shift_df) + 1)
    cats_ref = Reference(ws_shift, min_col=1, max_col=1, min_row=2, max_row=len(shift_df) + 1)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.width = 18; chart.height = 12
    ws_shift.add_chart(chart, "G2")

    # ---------- 缺陷类别分布（Pareto） ----------
    pareto_df = defect_pareto(clean_df)
    ws_defect = wb.create_sheet('缺陷类别分布')
    if pareto_df is not None and not pareto_df.empty:
        _add_dataframe_to_sheet(ws_defect, pareto_df)
        bar = BarChart()
        bar.type = "col"
        bar.title = "缺陷类别 Pareto 分析"
        bar.y_axis.title = "数量"
        data_ref = Reference(ws_defect, min_col=2, max_col=2, min_row=1, max_row=len(pareto_df) + 1)
        cats_ref = Reference(ws_defect, min_col=1, max_col=1, min_row=2, max_row=len(pareto_df) + 1)
        bar.add_data(data_ref, titles_from_data=True)
        bar.set_categories(cats_ref)
        line = LineChart()
        line_data = Reference(ws_defect, min_col=4, max_col=4, min_row=1, max_row=len(pareto_df) + 1)
        line.add_data(line_data, titles_from_data=True)
        line.y_axis.axId = 200
        line.y_axis.crosses = "max"
        bar.y_axis.crosses = "min"
        bar += line
        bar.width = 24; bar.height = 14
        ws_defect.add_chart(bar, "F2")
    else:
        ws_defect['A1'] = '无不良记录'

    # ---------- 缺陷趋势 ----------
    trend_df = defect_trend(clean_df, top_n=5)
    ws_defect_trend = wb.create_sheet('缺陷趋势')
    if trend_df is not None and not trend_df.empty:
        _add_dataframe_to_sheet(ws_defect_trend, trend_df)
        chart = LineChart()
        chart.title = "主要缺陷类型每日趋势"
        chart.y_axis.title = "数量"
        for col_idx in range(2, len(trend_df.columns) + 1):
            data_ref = Reference(ws_defect_trend, min_col=col_idx, max_col=col_idx,
                                 min_row=1, max_row=len(trend_df) + 1)
            chart.add_data(data_ref, titles_from_data=True)
        cats_ref = Reference(ws_defect_trend, min_col=1, max_col=1, min_row=2, max_row=len(trend_df) + 1)
        chart.set_categories(cats_ref)
        chart.width = 24; chart.height = 14
        ws_defect_trend.add_chart(chart, "H2")
    else:
        ws_defect_trend['A1'] = '无不良趋势数据'

    # ---------- 工位质量分析 ----------
    station_df = station_quality(clean_df)
    ws_station = wb.create_sheet('工位质量分析')
    _add_dataframe_to_sheet(ws_station, station_df)
    chart = BarChart()
    chart.type = "col"
    chart.title = "各工位良率对比"
    data_ref = Reference(ws_station, min_col=5, max_col=5, min_row=1, max_row=len(station_df) + 1)
    cats_ref = Reference(ws_station, min_col=1, max_col=1, min_row=2, max_row=len(station_df) + 1)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.width = 20; chart.height = 12
    ws_station.add_chart(chart, "G2")

    # ---------- 操作员绩效 ----------
    op_df = operator_top10(clean_df)
    ws_op = wb.create_sheet('操作员绩效')
    _add_dataframe_to_sheet(ws_op, op_df)
    chart = BarChart()
    chart.type = "col"
    chart.title = "操作员不良数量 TOP10"
    data_ref = Reference(ws_op, min_col=3, max_col=3, min_row=1, max_row=len(op_df) + 1)
    cats_ref = Reference(ws_op, min_col=1, max_col=1, min_row=2, max_row=len(op_df) + 1)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.width = 20; chart.height = 12
    ws_op.add_chart(chart, "E2")

    # ---------- 月度良率对比 ----------
    month_df = monthly_yield(clean_df)
    ws_month = wb.create_sheet('月度良率对比')
    _add_dataframe_to_sheet(ws_month, month_df)
    bar = BarChart()
    bar.type = "col"
    bar.title = "月度良率趋势"
    bar.y_axis.title = "良率 (%)"
    data_ref = Reference(ws_month, min_col=4, max_col=4, min_row=1, max_row=len(month_df) + 1)
    cats_ref = Reference(ws_month, min_col=1, max_col=1, min_row=2, max_row=len(month_df) + 1)
    bar.add_data(data_ref, titles_from_data=True)
    bar.set_categories(cats_ref)
    line = LineChart()
    line.add_data(data_ref, titles_from_data=True)
    line.y_axis.axId = 200
    bar += line
    bar.width = 22; bar.height = 12
    ws_month.add_chart(bar, "F2")

    # ---------- 根因分析 ----------
    ws_root = wb.create_sheet('根因分析')
    rc_summary = root_cause_summary(clean_df)
    if rc_summary is not None and not rc_summary.empty:
        fishbone_path = os.path.join(OUTPUT_DIR, 'fishbone_diagram.png')
        draw_fishbone(rc_summary, fishbone_path)
        if os.path.exists(fishbone_path):
            img = OpenpyxlImage(fishbone_path)
            img.width = 600; img.height = 300
            ws_root.add_image(img, 'A1')
        _add_dataframe_to_sheet_at(ws_root, rc_summary, start_row=22)
    else:
        ws_root['A1'] = '无不良数据，无法进行根因分析。'

    # ---------- 工艺参数影响 ----------
    ws_process = wb.create_sheet('工艺参数影响')
    if full_df is not None and not full_df.empty:
        impact_df = process_impact_analysis(full_df)
        _add_dataframe_to_sheet(ws_process, impact_df)
    else:
        ws_process['A1'] = '无工艺参数数据或获取失败'

    # ---------- SPC 控制图 ----------
    ws_spc = wb.create_sheet('SPC控制图')
    if full_df is not None and not full_df.empty and 'temperature' in full_df.columns:
        spc_result = spc_analysis_pipeline(full_df, param_col='temperature', subgroup_size=5)
        if spc_result is not None:
            img_path, limits = spc_result
            if os.path.exists(img_path):
                img = OpenpyxlImage(img_path)
                img.width = 780; img.height = 480
                ws_spc.add_image(img, 'A1')
                summary = pd.DataFrame({
                    '指标': ['子组大小', '总均值 X̿', '平均极差 R̄',
                            'X-bar UCL', 'X-bar LCL', 'R UCL', 'R LCL'],
                    '数值': [limits['subgroup_size'],
                            f"{limits['x_cl']:.3f}", f"{limits['r_cl']:.3f}",
                            f"{limits['x_ucl']:.3f}", f"{limits['x_lcl']:.3f}",
                            f"{limits['r_ucl']:.3f}", f"{limits['r_lcl']:.3f}"]
                })
                _add_dataframe_to_sheet_at(ws_spc, summary, start_row=28)
            else:
                ws_spc['A1'] = 'SPC 控制图生成失败'
        else:
            ws_spc['A1'] = 'SPC 分析失败：数据不足或温度值无效'
    else:
        ws_spc['A1'] = '无法获取工艺参数数据或缺少温度列'

    # ---------- 预测分析 ----------
    ws_pred = wb.create_sheet('预测分析')
    pred_ok_count = 0
    pred_ng_count = 0
    if full_df is not None and not full_df.empty and os.path.exists(os.path.join(OUTPUT_DIR, 'quality_model.pkl')):
        # 取最近 1000 条完整工艺数据
        pred_input = full_df.dropna(subset=['temperature','pressure','speed','humidity','设备编号','工单编号']).tail(1000).copy()
        if not pred_input.empty:
            pred_df = predict_batch(pred_input)
            if pred_df is not None:
                save_predictions_to_db(pred_df)
                display_cols = ['工单编号','temperature','pressure','speed','humidity','设备编号','预测结果','ng概率']
                _add_dataframe_to_sheet(ws_pred, pred_df[display_cols])
                pred_ok_count = (pred_df['预测结果']=='OK').sum()
                pred_ng_count = (pred_df['预测结果']=='NG').sum()
                # 饼图
                pie = PieChart()
                pie.title = "预测结果分布"
                # 在数据右侧添加辅助表
                aux_start_col = len(display_cols) + 2
                ws_pred.cell(row=1, column=aux_start_col, value='类别')
                ws_pred.cell(row=2, column=aux_start_col, value='OK')
                ws_pred.cell(row=3, column=aux_start_col, value='NG')
                ws_pred.cell(row=1, column=aux_start_col+1, value='数量')
                ws_pred.cell(row=2, column=aux_start_col+1, value=pred_ok_count)
                ws_pred.cell(row=3, column=aux_start_col+1, value=pred_ng_count)
                pie_data = Reference(ws_pred, min_col=aux_start_col+1, max_col=aux_start_col+1, min_row=1, max_row=3)
                pie_cats = Reference(ws_pred, min_col=aux_start_col, max_col=aux_start_col, min_row=2, max_row=3)
                pie.add_data(pie_data, titles_from_data=True)
                pie.set_categories(pie_cats)
                pie.width = 12; pie.height = 10
                ws_pred.add_chart(pie, f'{get_column_letter(aux_start_col+2)}1')
            else:
                ws_pred['A1'] = '模型文件存在但预测失败'
        else:
            ws_pred['A1'] = '无有效工艺数据用于预测'
    else:
        ws_pred['A1'] = '缺少工艺参数数据或模型，无法进行预测分析'

    # ---------- 数据明细（隐藏） ----------
    ws_detail = wb.create_sheet('数据明细')
    for r_idx, row in enumerate(dataframe_to_rows(clean_df, index=False, header=True), 1):
        for c_idx, value in enumerate(row, 1):
            ws_detail.cell(row=r_idx, column=c_idx, value=value)
    _style_workbook(ws_detail, len(clean_df.columns))
    ws_detail.sheet_state = 'hidden'

    # ---------- Dashboard（增强版） ----------
    ws_dash = wb.create_sheet('Dashboard')

    # 样式
    dark_fill = PatternFill(start_color='2C3E50', end_color='2C3E50', fill_type='solid')
    green_fill = PatternFill(start_color='27AE60', end_color='27AE60', fill_type='solid')
    red_fill = PatternFill(start_color='E74C3C', end_color='E74C3C', fill_type='solid')
    blue_fill = PatternFill(start_color='2980B9', end_color='2980B9', fill_type='solid')
    orange_fill = PatternFill(start_color='F39C12', end_color='F39C12', fill_type='solid')
    purple_fill = PatternFill(start_color='8E44AD', end_color='8E44AD', fill_type='solid')
    center_align = Alignment(horizontal='center', vertical='center')
    border = Border(left=Side(style='thin'), right=Side(style='thin'),
                    top=Side(style='thin'), bottom=Side(style='thin'))

    latest_date = clean_df['检测时间'].max().date() if not clean_df.empty else datetime.date.today()
    today_df = clean_df[clean_df['检测时间'].dt.date == latest_date] if not clean_df.empty else clean_df
    total_good = today_df['良品数量'].sum()
    total_bad = today_df['不良数量'].sum()
    total = total_good + total_bad
    today_ok_rate = (total_good / total * 100) if total > 0 else 0
    today_defects = int(total_bad)
    equip_bad = today_df.groupby('设备编号')['不良数量'].sum()
    top_device = equip_bad.idxmax() if not equip_bad.empty else '-'
    defect_series = today_df[today_df['检测结果'] == 'NG']['缺陷类别']
    top_defect = defect_series.mode()[0] if not defect_series.mode().empty else '-'
    pred_summary = get_prediction_summary(hours=1)

    # 标题
    ws_dash.merge_cells('A1:N1')
    ws_dash['A1'].value = '制造质量智能驾驶舱'
    ws_dash['A1'].font = Font(bold=True, size=24, color='FFFFFF')
    ws_dash['A1'].fill = dark_fill
    ws_dash['A1'].alignment = center_align
    ws_dash.row_dimensions[1].height = 45

    ws_dash.merge_cells('A2:N2')
    ws_dash['A2'].value = f'数据截止：{latest_date}   生成时间：{datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}   数据状态：正常'
    ws_dash['A2'].font = Font(size=10, italic=True, color='7F8C8D')
    ws_dash['A2'].alignment = Alignment(horizontal='center')

    # KPI 卡片
    # 卡片1
    ws_dash.merge_cells('A4:C6'); ws_dash['A4'].value = '今日良率'; ws_dash['A4'].font = Font(bold=True, size=12, color='FFFFFF')
    ws_dash['A4'].fill = green_fill; ws_dash['A4'].alignment = center_align; ws_dash['A4'].border = border
    ws_dash.merge_cells('D4:F6'); ws_dash['D4'].value = f'{today_ok_rate:.1f}%'
    ws_dash['D4'].font = Font(bold=True, size=32, color='FFFFFF'); ws_dash['D4'].fill = green_fill
    ws_dash['D4'].alignment = center_align; ws_dash['D4'].border = border

    # 卡片2
    ws_dash.merge_cells('H4:J6'); ws_dash['H4'].value = '今日不良'; ws_dash['H4'].font = Font(bold=True, size=12, color='FFFFFF')
    ws_dash['H4'].fill = red_fill; ws_dash['H4'].alignment = center_align; ws_dash['H4'].border = border
    ws_dash.merge_cells('K4:M6'); ws_dash['K4'].value = today_defects
    ws_dash['K4'].font = Font(bold=True, size=32, color='FFFFFF'); ws_dash['K4'].fill = red_fill
    ws_dash['K4'].alignment = center_align; ws_dash['K4'].border = border

    # 卡片3
    ws_dash.merge_cells('A8:C10'); ws_dash['A8'].value = '异常设备'; ws_dash['A8'].font = Font(bold=True, size=12, color='FFFFFF')
    ws_dash['A8'].fill = blue_fill; ws_dash['A8'].alignment = center_align; ws_dash['A8'].border = border
    ws_dash.merge_cells('D8:F10'); ws_dash['D8'].value = top_device
    ws_dash['D8'].font = Font(bold=True, size=32, color='FFFFFF'); ws_dash['D8'].fill = blue_fill
    ws_dash['D8'].alignment = center_align; ws_dash['D8'].border = border

    # 卡片4
    ws_dash.merge_cells('H8:J10'); ws_dash['H8'].value = '主要缺陷'; ws_dash['H8'].font = Font(bold=True, size=12, color='FFFFFF')
    ws_dash['H8'].fill = orange_fill; ws_dash['H8'].alignment = center_align; ws_dash['H8'].border = border
    ws_dash.merge_cells('K8:M10'); ws_dash['K8'].value = top_defect
    ws_dash['K8'].font = Font(bold=True, size=32, color='FFFFFF'); ws_dash['K8'].fill = orange_fill
    ws_dash['K8'].alignment = center_align; ws_dash['K8'].border = border

    # 预测风险卡片（优先使用内存中的预测统计，回退到数据库查询）
    if pred_ok_count + pred_ng_count > 0:
        total_pred = pred_ok_count + pred_ng_count
        ng_ratio = round(pred_ng_count / total_pred * 100, 2) if total_pred > 0 else 0
        risk_value = f"{ng_ratio:.1f}%"
        risk_detail = f"预测 {total_pred} 条，NG {pred_ng_count} 条"
    else:
        # 回退到数据库查询（最近 24 小时，因为刚写入的可能不在 1 小时内）
        pred_summary = get_prediction_summary(hours=24)
        if pred_summary['total'] > 0:
            risk_value = f"{pred_summary['ng_ratio']:.1f}%"
            risk_detail = f"预测 {pred_summary['total']} 条，NG {pred_summary['ng_count']} 条，平均概率 {pred_summary['avg_prob']}%"
        else:
            risk_value = 'N/A'
            risk_detail = '暂无预测数据（请确认模型已训练且工艺数据充足）'

    # 卡片样式
    ws_dash.merge_cells('A15:C16')
    ws_dash['A15'].value = '预测风险'
    ws_dash['A15'].font = Font(bold=True, size=12, color='FFFFFF')
    ws_dash['A15'].fill = purple_fill
    ws_dash['A15'].alignment = center_align
    ws_dash['A15'].border = border
    ws_dash.merge_cells('D15:F16')
    ws_dash['D15'].value = risk_value
    ws_dash['D15'].font = Font(bold=True, size=28, color='FFFFFF')
    ws_dash['D15'].fill = purple_fill
    ws_dash['D15'].alignment = center_align
    ws_dash['D15'].border = border
    ws_dash.merge_cells('A17:F17')
    ws_dash['A17'].value = risk_detail
    ws_dash['A17'].font = Font(size=9, color='333333')
    ws_dash['A17'].alignment = Alignment(horizontal='center')

    # 列宽
    for col in ['A','B','C','D','E','F','G','H','I','J','K','L','M','N']:
        ws_dash.column_dimensions[col].width = 12
    ws_dash.column_dimensions['A'].width = 14
    ws_dash.column_dimensions['H'].width = 14

    # 迷你趋势图（近7天良率）
    chart_line = LineChart(); chart_line.title = "近7天良率趋势"; chart_line.style = 2
    chart_line.y_axis.title = "良率(%)"
    if len(daily_df) >= 7:
        start_row = len(daily_df) - 5
    else:
        start_row = 2
    end_row = len(daily_df) + 1
    data_ref = Reference(wb['每日良率趋势'], min_col=4, max_col=4, min_row=start_row, max_row=end_row)
    cats_ref = Reference(wb['每日良率趋势'], min_col=1, max_col=1, min_row=start_row, max_row=end_row)
    chart_line.add_data(data_ref, titles_from_data=False)
    chart_line.set_categories(cats_ref)
    chart_line.width = 18; chart_line.height = 10
    ws_dash.add_chart(chart_line, "A19")

    # 设备不良 Top5 柱状图
    chart_bar = BarChart(); chart_bar.type = "col"; chart_bar.title = "设备不良率 Top5"; chart_bar.style = 2
    chart_bar.y_axis.title = "不良率(%)"
    equip_end = min(6, len(equip_df) + 1)
    equip_ref = Reference(wb['设备不良排名'], min_col=4, max_col=4, min_row=2, max_row=equip_end)
    equip_cats = Reference(wb['设备不良排名'], min_col=1, max_col=1, min_row=2, max_row=equip_end)
    chart_bar.add_data(equip_ref, titles_from_data=False)
    chart_bar.set_categories(equip_cats)
    chart_bar.width = 18; chart_bar.height = 10
    ws_dash.add_chart(chart_bar, "A33")

    # 缺陷分布饼图
    if pareto_df is not None and not pareto_df.empty:
        pie = PieChart(); pie.title = "缺陷类别分布"
        pie_end = min(len(pareto_df) + 1, 9)
        pie_ref = Reference(wb['缺陷类别分布'], min_col=2, max_col=2, min_row=2, max_row=pie_end)
        pie_cats = Reference(wb['缺陷类别分布'], min_col=1, max_col=1, min_row=2, max_row=pie_end)
        pie.add_data(pie_ref, titles_from_data=False)
        pie.set_categories(pie_cats)
        pie.width = 18; pie.height = 12
        ws_dash.add_chart(pie, "H12")

    ws_dash.sheet_properties.tabColor = "1F4E79"

    # 删除可能残留的空白 Sheet
    if 'Sheet' in wb.sheetnames:
        del wb['Sheet']

    # 将 Dashboard 移到最前
    wb.move_sheet('Dashboard', offset=-len(wb.sheetnames) + 1)

    # 安全保存
    safe_save(wb, filename)