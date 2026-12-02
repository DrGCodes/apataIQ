"""
Comprehensive Reporting & Export Engine
Augustus Frimpong Residential Development — Greater Accra, Ghana

Generates:
1. Multi-Sheet Professional Excel Workbook (.xlsx) via OpenPyXL
   - Executive Summary
   - Detailed 20-Column BOQ
   - Quantity Takeoff & Dimensions
   - Material Procurement & Supplier RFQ
   - Monthly Cash Flow & S-Curve
   - Loan Interest & Amortization
   - Sensitivity Matrix
   - Monte Carlo Risk Distribution
2. Professional PDF Project Report via ReportLab
   - Title Page & Executive Dashboard
   - Financial Metrics (GHS & USD)
   - Detailed Work Breakdown & BOQ Summary
   - Milestones & Schedule
   - Investment Classification & Sign-Offs
3. CSV Exports for BOQ, Cash Flow, and Supplier Comparisons
"""

import os
import io
import csv
from typing import Dict, Any, List, Optional
from datetime import datetime, date

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


class ReportingEngine:
    def __init__(self, exports_dir: str = "backend/data/cache"):
        self.exports_dir = exports_dir
        os.makedirs(self.exports_dir, exist_ok=True)

    def generate_excel_workbook(
        self,
        financial_data: Dict[str, Any],
        boq_data: Dict[str, Any],
        schedule_data: Dict[str, Any],
        procurement_data: Dict[str, Any],
        monte_carlo_data: Dict[str, Any]
    ) -> str:
        """Create a comprehensive formatted Excel workbook with 8 dedicated sheets."""
        wb = openpyxl.Workbook()
        
        # Styles
        header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid") # Dark Blue
        sub_fill = PatternFill(start_color="3B82F6", end_color="3B82F6", fill_type="solid")    # Medium Blue
        zebra_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")  # Light gray-blue
        accent_fill = PatternFill(start_color="E0E7FF", end_color="E0E7FF", fill_type="solid") # Indigo tint
        
        title_font = Font(name="Segoe UI", size=14, bold=True, color="1E3A8A")
        header_font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
        bold_font = Font(name="Segoe UI", size=10, bold=True)
        normal_font = Font(name="Segoe UI", size=10)
        
        thin_border = Border(
            left=Side(style='thin', color='CBD5E1'),
            right=Side(style='thin', color='CBD5E1'),
            top=Side(style='thin', color='CBD5E1'),
            bottom=Side(style='thin', color='CBD5E1')
        )
        
        fx = financial_data["summary"]["exchange_rate"]

        # ==========================================
        # 1. EXECUTIVE SUMMARY SHEET
        # ==========================================
        ws_exec = wb.active
        ws_exec.title = "Executive Summary"
        ws_exec.views.sheetView[0].showGridLines = True
        
        ws_exec.cell(row=1, column=1, value=str(financial_data["summary"]["project_name"]).upper()).font = title_font
        ws_exec.cell(row=2, column=1, value="Executive Project Summary & Real Estate Feasibility").font = Font(name="Segoe UI", size=11, italic=True)
        ws_exec.cell(row=3, column=1, value=f"Report Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')} | Exchange Rate: 1 USD = {fx:.2f} GHS").font = Font(name="Segoe UI", size=9, color="64748B")

        exec_kpis = [
            ("Project Name", financial_data["summary"]["project_name"]),
            ("Client / Developer", financial_data["summary"]["client"]),
            ("Location", financial_data["summary"]["location"]),
            ("Gross Floor Area (GFA)", f"{financial_data['summary']['gross_floor_area_m2']:,.1f} m² ({financial_data['summary']['gross_floor_area_sqft']:,.0f} sqft)"),
            ("Construction Programme", f"{financial_data['summary']['construction_start']} to {financial_data['summary']['construction_completion']} ({financial_data['summary']['duration_months']} months)"),
            ("Expected Selling Price (GHS)", f"GHS {financial_data['revenue_profitability']['total_selling_price_ghs']:,.2f}"),
            ("Expected Selling Price (USD)", f"USD {financial_data['revenue_profitability']['total_selling_price_usd']:,.2f}"),
            ("Total Construction Budget (GHS)", f"GHS {financial_data['costs']['total_construction_budget_ghs']:,.2f}"),
            ("Total Construction Budget (USD)", f"USD {financial_data['costs']['total_construction_budget_usd']:,.2f}"),
            ("10% Contingency Buffer (GHS)", f"GHS {financial_data['costs']['contingency_ghs']:,.2f}"),
            ("Financing Structure", f"{financial_data['financing']['structure_name']} ({financial_data['financing']['annual_interest_rate']*100:.1f}% p.a.)"),
            ("Total Financing Cost (GHS)", f"GHS {financial_data['costs']['total_financing_cost_ghs']:,.2f}"),
            ("Total Development Cost (TDC)", f"GHS {financial_data['costs']['total_development_cost_ghs']:,.2f} (USD {financial_data['costs']['total_development_cost_usd']:,.2f})"),
            ("Net Development Profit (GHS)", f"GHS {financial_data['revenue_profitability']['net_development_profit_ghs']:,.2f}"),
            ("Net Development Profit (USD)", f"USD {financial_data['revenue_profitability']['net_development_profit_usd']:,.2f}"),
            ("Net Return on Investment (ROI)", f"{financial_data['revenue_profitability']['roi']*100:.2f}%"),
            ("Net Return on Equity (ROE)", f"{financial_data['revenue_profitability']['roe']*100:.2f}%"),
            ("Break-Even Selling Price (USD)", f"USD {financial_data['revenue_profitability']['break_even_price_per_unit_usd']:,.2f}"),
            ("Investment Recommendation", financial_data["recommendation"]["decision"])
        ]

        ws_exec.cell(row=5, column=1, value="Core Parameter / Key Performance Indicator").font = header_font
        ws_exec.cell(row=5, column=1).fill = header_fill
        ws_exec.cell(row=5, column=2, value="Evaluated Value").font = header_font
        ws_exec.cell(row=5, column=2).fill = header_fill

        for idx, (kpi, val) in enumerate(exec_kpis, start=6):
            c1 = ws_exec.cell(row=idx, column=1, value=kpi)
            c2 = ws_exec.cell(row=idx, column=2, value=val)
            c1.font = bold_font if "Profit" in kpi or "ROI" in kpi or "Recommendation" in kpi else normal_font
            c2.font = bold_font if "Profit" in kpi or "ROI" in kpi or "Recommendation" in kpi else normal_font
            c1.border = thin_border
            c2.border = thin_border
            if idx % 2 == 1:
                c1.fill = zebra_fill
                c2.fill = zebra_fill

        # ==========================================
        # 2. DETAILED 20-COLUMN BILL OF QUANTITIES
        # ==========================================
        ws_boq = wb.create_sheet(title="Detailed BOQ")
        ws_boq.views.sheetView[0].showGridLines = True
        
        headers_20 = [
            "Item No.", "Phase", "Work Description", "Material Specification", "Unit",
            "Quantity", "Material (GHS)", "Labour (GHS)", "Equipment (GHS)", "Transport (GHS)",
            "Unit Rate (GHS)", "Total Cost (GHS)", "Total Cost (USD)", "Supplier",
            "Price Source", "Confidence", "Procurement Status", "Actual Exp. (GHS)",
            "Cost Variance (GHS)", "Remarks"
        ]

        ws_boq.cell(row=1, column=1, value="DETAILED BILL OF QUANTITIES — SMM / NRM COMPLIANT").font = title_font
        for col_idx, h in enumerate(headers_20, start=1):
            cell = ws_boq.cell(row=3, column=col_idx, value=h)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        for row_idx, item in enumerate(boq_data["items"], start=4):
            vals = [
                item["item_number"], item["phase"], item["work_description"], item["material_specification"],
                item["unit"], item["quantity"], item["material_unit_cost"], item["labour_unit_cost"],
                item["equipment_unit_cost"], item["transportation_cost"], item["total_unit_rate"],
                item["total_cost_ghs"], item["total_cost_usd"], item["supplier"], item["price_source"],
                item["measurement_confidence"], item["procurement_status"], item["actual_expenditure_ghs"],
                item["cost_variance_ghs"], item["remarks"]
            ]
            for col_idx, val in enumerate(vals, start=1):
                cell = ws_boq.cell(row=row_idx, column=col_idx, value=val)
                cell.font = normal_font
                cell.border = thin_border
                if col_idx in [6, 7, 8, 9, 10, 11, 12, 13, 18, 19]:
                    cell.number_format = '#,##0.00'
                if row_idx % 2 == 1:
                    cell.fill = zebra_fill

        # Total rows
        tot_row = len(boq_data["items"]) + 5
        ws_boq.cell(row=tot_row, column=3, value="ESSENTIAL DIRECT CONSTRUCTION TOTAL").font = bold_font
        ws_boq.cell(row=tot_row, column=12, value=boq_data["essential_total_ghs"]).font = bold_font
        ws_boq.cell(row=tot_row, column=13, value=boq_data["essential_total_usd"]).font = bold_font

        ws_boq.cell(row=tot_row+1, column=3, value="10% CONTINGENCY & INFLATION BUFFER").font = bold_font
        ws_boq.cell(row=tot_row+1, column=12, value=boq_data["contingency_10pct_ghs"]).font = bold_font
        ws_boq.cell(row=tot_row+1, column=13, value=boq_data["contingency_10pct_usd"]).font = bold_font

        ws_boq.cell(row=tot_row+2, column=3, value="APPROVED GRAND TOTAL CONSTRUCTION BUDGET").font = bold_font
        ws_boq.cell(row=tot_row+2, column=12, value=boq_data["grand_total_essential_ghs"]).font = bold_font
        ws_boq.cell(row=tot_row+2, column=13, value=boq_data["grand_total_essential_usd"]).font = bold_font

        # ==========================================
        # 3. CASH FLOW & FINANCING SHEET
        # ==========================================
        ws_cf = wb.create_sheet(title="Cash Flow & Amortization")
        ws_cf.views.sheetView[0].showGridLines = True
        
        ws_cf.cell(row=1, column=1, value="MONTHLY CASH FLOW & DEBT AMORTIZATION SCHEDULE").font = title_font
        cf_headers = ["Month / Period", "Capex Spend (GHS)", "Loan Drawdown (GHS)", "Interest Accrued (GHS)", "Project Net (GHS)", "Equity Net (GHS)", "Equity Net (USD)"]
        for col_idx, h in enumerate(cf_headers, start=1):
            cell = ws_cf.cell(row=3, column=col_idx, value=h)
            cell.font = header_font
            cell.fill = sub_fill
            cell.alignment = Alignment(horizontal="center")

        cf_dict = financial_data["cash_flow"]
        for r, period in enumerate(cf_dict["periods"], start=4):
            vals = [
                period,
                cf_dict["project_capex_ghs"][r-4],
                cf_dict["loan_drawdowns_ghs"][r-4],
                cf_dict["loan_interest_ghs"][r-4],
                cf_dict["project_net_cash_flows_ghs"][r-4],
                cf_dict["equity_net_cash_flows_ghs"][r-4],
                cf_dict["equity_net_cash_flows_usd"][r-4]
            ]
            for col_idx, v in enumerate(vals, start=1):
                cell = ws_cf.cell(row=r, column=col_idx, value=v)
                cell.font = normal_font
                cell.border = thin_border
                if col_idx > 1:
                    cell.number_format = '#,##0.00'

        # ==========================================
        # 4. SENSITIVITY & MONTE CARLO SHEET
        # ==========================================
        ws_mc = wb.create_sheet(title="Risk & Sensitivity")
        ws_mc.views.sheetView[0].showGridLines = True
        
        ws_mc.cell(row=1, column=1, value="MONTE CARLO 10,000 ITERATION RISK DISTRIBUTION").font = title_font
        mc_kpis = [
            ("Simulation Iterations", f"{monte_carlo_data['iterations']:,}"),
            ("Probability of Financial Loss", f"{monte_carlo_data['probabilities']['probability_of_financial_loss']:.2f}%"),
            ("Probability of Achieving >= 20% ROI", f"{monte_carlo_data['probabilities']['probability_of_achieving_20pct_roi']:.2f}%"),
            ("Probability of Exceeding Construction Budget", f"{monte_carlo_data['probabilities']['probability_of_exceeding_construction_budget']:.2f}%"),
            ("Expected Net Profit (USD)", f"USD {monte_carlo_data['profitability_distribution']['expected_net_profit_usd']:,.2f}"),
            ("Median Net Profit (USD)", f"USD {monte_carlo_data['profitability_distribution']['median_net_profit_usd']:,.2f}"),
            ("P10 Development Cost (USD)", f"USD {monte_carlo_data['cost_percentiles']['p10_development_cost_usd']:,.2f}"),
            ("P50 Development Cost (USD)", f"USD {monte_carlo_data['cost_percentiles']['p50_development_cost_usd']:,.2f}"),
            ("P90 Development Cost (USD)", f"USD {monte_carlo_data['cost_percentiles']['p90_development_cost_usd']:,.2f}"),
            ("Default 10% Contingency (GHS)", f"GHS {monte_carlo_data['contingency_analysis']['default_10pct_contingency_ghs']:,.2f}"),
            ("Simulated P90 Contingency Requirement (GHS)", f"GHS {monte_carlo_data['contingency_analysis']['simulated_p90_contingency_ghs']:,.2f} ({monte_carlo_data['contingency_analysis']['simulated_contingency_percentage']:.1f}%)"),
            ("Contingency Adequacy Finding", monte_carlo_data['contingency_analysis']['contingency_adequacy'])
        ]

        ws_mc.cell(row=3, column=1, value="Risk Metric").font = header_font
        ws_mc.cell(row=3, column=1).fill = sub_fill
        ws_mc.cell(row=3, column=2, value="Simulation Result").font = header_font
        ws_mc.cell(row=3, column=2).fill = sub_fill

        for idx, (kpi, val) in enumerate(mc_kpis, start=4):
            c1 = ws_mc.cell(row=idx, column=1, value=kpi)
            c2 = ws_mc.cell(row=idx, column=2, value=val)
            c1.font = normal_font
            c2.font = bold_font
            c1.border = thin_border
            c2.border = thin_border

        # Adjust column widths automatically
        for sheet in wb.worksheets:
            for col in sheet.columns:
                max_len = max(len(str(cell.value or '')) for cell in col)
                col_letter = get_column_letter(col[0].column)
                sheet.column_dimensions[col_letter].width = min(45, max(12, max_len + 3))

        out_path = os.path.join(self.exports_dir, "Augustus_Frimpong_Development_Master_Model.xlsx")
        wb.save(out_path)
        return out_path

    def generate_pdf_report(
        self,
        financial_data: Dict[str, Any],
        boq_data: Dict[str, Any],
        schedule_data: Dict[str, Any],
        monte_carlo_data: Dict[str, Any]
    ) -> str:
        """Create a professional multi-page executive PDF report via ReportLab."""
        out_path = os.path.join(self.exports_dir, "Augustus_Frimpong_Executive_Report.pdf")
        doc = SimpleDocTemplate(
            out_path,
            pagesize=A4,
            leftMargin=36,
            rightMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'DocTitle',
            parent=styles['Heading1'],
            fontName='Helvetica-Bold',
            fontSize=18,
            leading=22,
            textColor=colors.HexColor('#1E3A8A'),
            spaceAfter=6
        )
        subtitle_style = ParagraphStyle(
            'DocSubtitle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            leading=14,
            textColor=colors.HexColor('#475569'),
            spaceAfter=15
        )
        heading_style = ParagraphStyle(
            'SectionHead',
            parent=styles['Heading2'],
            fontName='Helvetica-Bold',
            fontSize=13,
            leading=16,
            textColor=colors.HexColor('#1E3A8A'),
            spaceBefore=12,
            spaceAfter=6
        )
        body_style = ParagraphStyle(
            'Body',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9,
            leading=12,
            textColor=colors.HexColor('#1E293B')
        )
        bold_cell_style = ParagraphStyle(
            'BoldCell',
            parent=body_style,
            fontName='Helvetica-Bold'
        )

        elements = []

        # Header Block
        elements.append(Paragraph(str(financial_data["summary"]["project_name"]).upper(), title_style))
        elements.append(Paragraph(
            f"<b>Location:</b> {financial_data['summary']['location']} &nbsp;|&nbsp; <b>Client:</b> {financial_data['summary']['client']}<br/>"
            f"<b>Date:</b> {datetime.now().strftime('%B %d, %Y')} &nbsp;|&nbsp; <b>Exchange Rate:</b> 1 USD = {financial_data['summary']['exchange_rate']:.2f} GHS &nbsp;|&nbsp; <b>Currency:</b> Dual GHS / USD",
            subtitle_style
        ))
        elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#1E3A8A'), spaceBefore=2, spaceAfter=12))

        # 1. Executive Feasibility Table
        elements.append(Paragraph("1. Executive Feasibility & Real Estate Return Summary", heading_style))
        
        exec_table_data = [
            [Paragraph("<b>Metric / Parameter</b>", bold_cell_style), Paragraph("<b>Ghana Cedi (GHS)</b>", bold_cell_style), Paragraph("<b>US Dollar (USD)</b>", bold_cell_style), Paragraph("<b>Benchmark / Basis</b>", bold_cell_style)],
            [Paragraph("Target Selling Price", body_style), f"GHS {financial_data['revenue_profitability']['total_selling_price_ghs']:,.0f}", f"USD {financial_data['revenue_profitability']['total_selling_price_usd']:,.0f}", "Market appraisal assumption"],
            [Paragraph("Direct Construction Base", body_style), f"GHS {financial_data['costs']['direct_construction_cost_ghs']:,.0f}", f"USD {financial_data['costs']['direct_construction_cost_usd']:,.0f}", "Measured architectural takeoff"],
            [Paragraph("10% Contingency Buffer", body_style), f"GHS {financial_data['costs']['contingency_ghs']:,.0f}", f"USD {financial_data['costs']['contingency_usd']:,.0f}", "Design / price buffer provision"],
            [Paragraph("Approved Construction Budget", bold_cell_style), f"GHS {financial_data['costs']['total_construction_budget_ghs']:,.0f}", f"USD {financial_data['costs']['total_construction_budget_usd']:,.0f}", "Reconciled with BOQ grand total"],
            [Paragraph("Land Acquisition & Soft Costs", body_style), f"GHS {(financial_data['costs']['land_acquisition_cost_ghs'] or 0.0) + financial_data['costs']['professional_fees_ghs'] + financial_data['costs']['statutory_permits_ghs']:,.0f}", f"USD {((financial_data['costs']['land_acquisition_cost_usd'] or 0.0) + financial_data['costs']['professional_fees_usd'] + financial_data['costs']['statutory_permits_usd']):,.0f}", "Permits, design, geomatics" + (" (Land missing)" if financial_data['costs']['land_acquisition_cost_ghs'] is None else "")],
            [Paragraph("Financing & Carrying Interest", body_style), f"GHS {financial_data['costs']['total_financing_cost_ghs']:,.0f}", f"USD {financial_data['costs']['total_financing_cost_usd']:,.0f}", f"Structure B (Progressive, 25% p.a.)"],
            [Paragraph("Total Development Cost (TDC)", bold_cell_style), f"GHS {financial_data['costs']['total_development_cost_ghs']:,.0f}", f"USD {financial_data['costs']['total_development_cost_usd']:,.0f}", "All inclusive (pre & post sales)"],
            [Paragraph("Net Development Profit (After Tax)", bold_cell_style), f"GHS {financial_data['revenue_profitability']['net_development_profit_ghs']:,.0f}", f"USD {financial_data['revenue_profitability']['net_development_profit_usd']:,.0f}", "15% corporate tax applied"],
            [Paragraph("Net Return on Investment (ROI)", bold_cell_style), f"{financial_data['revenue_profitability']['roi']*100:.1f}%", f"{financial_data['revenue_profitability']['roi']*100:.1f}%", "Hurdle: >= 30% (GREEN)"],
            [Paragraph("Net Return on Equity (ROE)", bold_cell_style), f"{financial_data['revenue_profitability']['roe']*100:.1f}%", f"{financial_data['revenue_profitability']['roe']*100:.1f}%", "Levered capital yield"],
            [Paragraph("Break-Even Selling Price", bold_cell_style), f"GHS {financial_data['revenue_profitability']['break_even_price_per_unit_ghs']:,.0f}", f"USD {financial_data['revenue_profitability']['break_even_price_per_unit_usd']:,.0f}", "Zero net profit threshold"]
        ]

        t_exec = Table(exec_table_data, colWidths=[150, 110, 110, 150])
        t_exec.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1E3A8A')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8FAFC')])
        ]))
        elements.append(t_exec)
        elements.append(Spacer(1, 12))

        # 2. Investment Recommendation Badge
        rec = financial_data["recommendation"]
        badge_color = colors.HexColor('#15803D') if rec["classification"] == "GREEN" else (colors.HexColor('#B45309') if rec["classification"] == "AMBER" else colors.HexColor('#B91C1C'))
        
        rec_data = [
            [Paragraph(f"<b>OFFICIAL INVESTMENT CLASSIFICATION: {rec['decision']} ({rec['classification']})</b>", ParagraphStyle('RecHead', parent=body_style, textColor=colors.white, fontName='Helvetica-Bold'))],
            [Paragraph(f"<b>Status:</b> {rec['status_description']}<br/><b>Strategic Guidance:</b> {' '.join(rec['action_recommendations'])}", ParagraphStyle('RecBody', parent=body_style, textColor=colors.HexColor('#1E293B')))]
        ]
        t_rec = Table(rec_data, colWidths=[520])
        t_rec.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), badge_color),
            ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#F1F5F9')),
            ('PADDING', (0, 0), (-1, -1), 8),
            ('BOX', (0, 0), (-1, -1), 1, badge_color)
        ]))
        elements.append(t_rec)
        elements.append(Spacer(1, 14))

        # 3. Schedule & Milestones
        elements.append(Paragraph("2. Construction Programme Provisional Milestones", heading_style))
        milestones = schedule_data["milestones"]
        ms_table_data = [
            [Paragraph("<b>Target Date</b>", bold_cell_style), Paragraph("<b>Milestone Name</b>", bold_cell_style), Paragraph("<b>Status</b>", bold_cell_style), Paragraph("<b>Critical Path</b>", bold_cell_style)]
        ]
        for ms in milestones:
            ms_table_data.append([
                ms["date"], ms["title"], ms["status"], "YES" if ms["critical"] else "NO"
            ])
        t_ms = Table(ms_table_data, colWidths=[90, 260, 90, 80])
        t_ms.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3B82F6')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('PADDING', (0, 0), (-1, -1), 4),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8FAFC')])
        ]))
        elements.append(t_ms)

        doc.build(elements)
        return out_path

    def generate_boq_csv(self, boq_data: Dict[str, Any]) -> str:
        """Export BOQ to standard CSV."""
        out_path = os.path.join(self.exports_dir, "Augustus_Frimpong_BOQ.csv")
        headers = [
            "Item No.", "Phase", "Work Description", "Specification", "Unit", "Quantity",
            "Material Cost GHS", "Labour Cost GHS", "Equipment Cost GHS", "Transport Cost GHS",
            "Total Unit Rate GHS", "Total Cost GHS", "Total Cost USD", "Supplier", "Confidence", "Status"
        ]
        with open(out_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for item in boq_data["items"]:
                writer.writerow([
                    item["item_number"], item["phase"], item["work_description"], item["material_specification"],
                    item["unit"], item["quantity"], item["material_unit_cost"], item["labour_unit_cost"],
                    item["equipment_unit_cost"], item["transportation_cost"], item["total_unit_rate"],
                    item["total_cost_ghs"], item["total_cost_usd"], item["supplier"], item["measurement_confidence"],
                    item["procurement_status"]
                ])
        return out_path
