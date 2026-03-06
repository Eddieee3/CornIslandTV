import pandas as pd
import io
from datetime import datetime

MESES_ES = {
    '01': 'Enero', '02': 'Febrero', '03': 'Marzo', '04': 'Abril',
    '05': 'Mayo', '06': 'Junio', '07': 'Julio', '08': 'Agosto',
    '09': 'Septiembre', '10': 'Octubre', '11': 'Noviembre', '12': 'Diciembre'
}

def mes_nombre(mes_str):
    """Convert YYYY-MM to 'Mes YYYY'"""
    try:
        year, m = mes_str.split('-')
        return f"{MESES_ES.get(m, m)} {year}"
    except:
        return mes_str

def generar_reporte_excel(pagos, eventos, mes=''):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        # ── Sheet 1: Pagos del mes ──────────────────────────────────────────
        if pagos:
            rows_pagos = []
            for p in pagos:
                rows_pagos.append({
                    'ID Cliente': p.client_id,
                    'Nombre Cliente': p.client.name,
                    'Barrio': p.client.neighborhood.name if p.client.neighborhood else '',
                    'Monto (C$)': p.amount,
                    'Mes Pagado': mes_nombre(p.month_paid),
                    'Fecha Pago': p.date.strftime('%d/%m/%Y %H:%M'),
                    'Notas': p.notes or ''
                })
            df_pagos = pd.DataFrame(rows_pagos)
            df_pagos.to_excel(writer, sheet_name='Pagos del Mes', index=False)
            # totals row
            ws = writer.sheets['Pagos del Mes']
            total_row = len(rows_pagos) + 2
            ws.cell(row=total_row, column=1).value = 'TOTAL'
            ws.cell(row=total_row, column=4).value = sum(p.amount for p in pagos)
        else:
            pd.DataFrame([{'Nota': f'Sin pagos para {mes_nombre(mes)}'}]).to_excel(
                writer, sheet_name='Pagos del Mes', index=False)

        # ── Sheet 2: Eventos del mes ────────────────────────────────────────
        if eventos:
            rows_ev = []
            for e in eventos:
                rows_ev.append({
                    'ID': e.id,
                    'Cliente': e.client.name,
                    'Barrio': e.client.neighborhood.name if e.client.neighborhood else '',
                    'Tipo': e.event_type,
                    'Fecha': e.date.strftime('%d/%m/%Y %H:%M'),
                    'Notas': e.notes or ''
                })
            df_ev = pd.DataFrame(rows_ev)
            # Filter by month if provided
            if mes:
                year, m = mes.split('-')
                df_ev_mes = pd.DataFrame([
                    r for r, e in zip(rows_ev, eventos)
                    if e.date.strftime('%Y-%m') == mes
                ])
                if not df_ev_mes.empty:
                    df_ev_mes.to_excel(writer, sheet_name='Eventos del Mes', index=False)
                else:
                    pd.DataFrame([{'Nota': 'Sin eventos este mes'}]).to_excel(
                        writer, sheet_name='Eventos del Mes', index=False)
            # All events summary
            df_ev.to_excel(writer, sheet_name='Todos los Eventos', index=False)
        else:
            pd.DataFrame([{'Nota': 'Sin eventos registrados'}]).to_excel(
                writer, sheet_name='Eventos del Mes', index=False)

    output.seek(0)
    return output
