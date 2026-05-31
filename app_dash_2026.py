import dash
from dash import dcc, html, Input, Output, State, dash_table, callback_context
import pandas as pd
import plotly.graph_objects as go
from Datenanalyse_Funktion_2026 import TransfusionAnalyzerDash

# Externe Skripte für den PDF-Export (html2pdf)
external_scripts = ['https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.1/html2pdf.bundle.min.js']

# ==============================================================================
# 1. INITIALISIERUNG
# ==============================================================================
app = dash.Dash(__name__, 
                external_stylesheets=['https://codepen.io/chriddyp/pen/bWLwgP.css'],
                external_scripts=external_scripts)
server = app.server 

# Initialisierung der Backend-Klasse mit den synthetischen CSV-Dateien und Metadaten
analyzer = TransfusionAnalyzerDash(
    '2026-02-21_Transfusion_Synthetic_Long.csv', 
    '2025-12-21_Transfusion_DataDictionary_v1.csv', 
    '2025-12-21_Transfusion_Codebook_v1.csv',
    '2026-02-21_Transfusion_Synthetic_Patients.csv',
    '2026-02-21_Transfusion_Synthetic_Episodes.csv',
    'snomed_master_graph.json'
)

# Abrufen der verfügbaren Variablen und Krankenhäuser für die Filter
available_vars = analyzer.get_available_variables()
hospitales_disponibles = sorted(analyzer.df['Location'].unique())


# ==============================================================================
# 2. LAYOUT (Benutzeroberfläche)
# ==============================================================================
app.layout = html.Div([
    
    # --- ZENTRALER CONTAINER FÜR DAS DASHBOARD ---
    html.Div([

        # --- KOPFBEREICH (Header) ---
        html.Div([
            html.H1("Transfusion Registry Dashboard", style={
                        'textAlign': 'center', 
                        'color': '#0f3971',                   
                        'fontFamily': "'Roboto Slab', serif", 
                        'fontWeight': '400',                  
                        'marginBottom': '5px'
            }),
            html.P("Automated biostatistics pipeline for OSSE clinical registries", style={
                        'textAlign': 'center', 
                        'color': '#35568d',                 
                        'fontFamily': "'Montserrat', sans-serif", 
                        'fontSize': '16px',
                        'textTransform': 'uppercase',       
                        'letterSpacing': '1px'              
            }),
            # Anzeige der Gesamtpatientenzahl
            html.H4(f"Total Patients in Transfusionsregistry: {analyzer.total_patients_count}", 
                    style={
                        'textAlign': 'center', 
                        'color': '#b12320',                   
                        'marginTop': '15px', 
                        'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif", 
                        'fontSize': '24px',
                        'fontWeight': 'normal'                
                    })
        ], style={'padding': '20px', 'backgroundColor': 'white', 'marginBottom': '20px'}),

        # --- STEUERUNGSEBENE (Controls Panel) ---
        html.Div([
            
            # --- 1. GLOBALE FILTER (Krankenhaus & Zeitraum) ---
            html.Div([
                # Krankenhaus-Filter
                html.Div([
                    html.Label("Hospital Location:", style={'color': '#0f3971', 'fontWeight': 'bold', 'fontSize': '18px', 'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif", 'display': 'block', 'marginBottom': '8px'}),
                    dcc.Dropdown(
                        id='hospital-dropdown',
                        options=[{'label': 'All Hospitals', 'value': 'all'}] + 
                                [{'label': h, 'value': h} for h in hospitales_disponibles],
                        value='all',
                        clearable=False,
                        style={'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif", 'fontSize': '16px', 'height': '40px'}
                    )
                ], style={'flex': '1', 'marginRight': '20px'}),

                # Datums-Filter
                html.Div([
                    html.Label("Time Period:", style={'color': '#0f3971', 'fontWeight': 'bold', 'fontSize': '18px', 'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif", 'display': 'block', 'marginBottom': '8px'}),
                    html.Div([
                        dcc.DatePickerRange(
                            id='date-picker-range',
                            # Minimum und Maximum direkt aus den Daten des Analyzers abrufen
                            min_date_allowed=analyzer.df['Episode_Date'].min(),
                            max_date_allowed=analyzer.df['Episode_Date'].max(),
                            start_date=analyzer.df['Episode_Date'].min(),
                            end_date=analyzer.df['Episode_Date'].max(),
                            display_format='DD.MM.YYYY',
                            style={'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif", 'fontSize': '16px', 'width': '100%'} 
                        )
                    ], style={'width': '100%'}) 
                ], style={'flex': '1'})

            ], style={
                'padding': '15px', 
                'borderBottom': '2px solid #ddd', 
                'marginBottom': '10px',
                'display': 'flex',        
                'alignItems': 'flex-start', 
                'flexWrap': 'wrap'
            }),
            

            # --- 2. ANALYSEMODUS ---
            html.Div([
                html.Label("Analysis Mode:", style={'color': '#0f3971', 'fontWeight': 'bold', 'fontSize': '18px', 'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif"}),
                dcc.RadioItems(
                    id='analysis-mode',
                    options=[
                     {'label': '📊 General Overview', 'value': 'cross'},
                     {'label': '📈 Evolution by Episode', 'value': 'long'},
                     {'label': '📐 Correlation', 'value': 'corr'} 
                 ],
                    value='cross',
                    labelStyle={'display': 'inline-block', 'marginRight': '30px', 'fontSize': '18px', 'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif"}
                )
            ], style={'padding': '15px', 'marginBottom': '10px'}),

            # --- 3. VARIABLENAUSWAHL (Linke & Rechte Spalte) ---
            html.Div([
                # LINKE SPALTE (Hauptvariable)
                html.Div([
                    html.Label("1. Main Variable Source:", style={'color': '#35568d', 'fontWeight': 'bold', 'fontSize': '18px', 'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif"}),
                    dcc.Dropdown(
                        id='main-form-id',
                        options=[
                            {'label': 'Basic Data (541)', 'value': '541'},
                            {'label': 'Baseline / Transfusion (433)', 'value': '433'},
                            {'label': 'Follow-up (435)', 'value': '435'}
                        ],
                        value='433',
                        clearable=False,
                        style={'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif", 'fontSize': '16px'}
                    ),
                    html.Label("Select Variable:", style={'marginTop': '10px', 'display': 'block'}),
                    dcc.Dropdown(id='main-variable-dropdown', style={'width': '100%', 'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif", 'fontSize': '16px'}),
                    
                    # SNOMED-Optionen (erscheinen nur bei entsprechenden Variablen)
                    html.Div([
                        html.Label("SNOMED Display Mode:", style={'fontWeight': 'bold', 'color': '#0f3971', 'marginTop': '15px'}),
                        dcc.RadioItems(
                            id='snomed-mode-selector',
                            options=[
                                {'label': ' ⚕️ Disease/Term', 'value': 'term'},
                                {'label': ' 📍 Anatomical Site', 'value': 'location'}
                            ],
                            value='term',
                            labelStyle={'display': 'inline-block', 'marginRight': '15px', 'fontFamily': 'Calibri, sans-serif'}
                        )
                    ], id='snomed-options-container', style={'display': 'none', 'padding': '10px', 'backgroundColor': '#e8f4f8', 'borderRadius': '5px', 'marginTop': '10px'})
                ], style={'padding': '15px', 'backgroundColor': '#f8fbff', 'borderRadius': '8px', 'border': '1px solid #d1d9e0', 'minWidth': '0'}),

                # RECHTE SPALTE (Subgruppen-Variable)
                html.Div([
                    html.Label("2. Subgroup Variable Source:", style={'color': '#ef312d', 'fontWeight': 'bold', 'fontSize': '18px', 'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif"}),
                    dcc.Dropdown(
                        id='filter-form-id',
                        options=[
                            {'label': 'Basic Data (541)', 'value': '541'},
                            {'label': 'Baseline / Transfusion (433)', 'value': '433'},
                            {'label': 'Follow-up (435)', 'value': '435'}
                        ],
                        placeholder="Optional...",
                        clearable=True,
                        style={'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif", 'fontSize': '16px'}
                    ),
                    html.Label("Select Variable:", style={'marginTop': '10px', 'display': 'block'}),
                    dcc.Dropdown(id='filter-variable-dropdown', style={'width': '100%', 'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif", 'fontSize': '16px'}),
                    
                    # SNOMED-Optionen für den Subgruppen-Filter
                    html.Div([
                        html.Label("SNOMED Display Mode:", style={'fontWeight': 'bold', 'color': '#ef312d', 'marginTop': '15px'}),
                        dcc.RadioItems(
                            id='snomed-mode-selector-filter',
                            options=[
                                {'label': ' ⚕️ Disease/Term', 'value': 'term'},
                                {'label': ' 📍 Anatomical Site', 'value': 'location'}
                            ],
                            value='term',
                            labelStyle={'display': 'inline-block', 'marginRight': '15px', 'fontFamily': 'Calibri, sans-serif'}
                        )
                    ], id='snomed-options-container-filter', style={'display': 'none', 'padding': '10px', 'backgroundColor': '#fff5f0', 'borderRadius': '5px', 'marginTop': '10px'})

                ], style={'padding': '15px', 'backgroundColor': '#fff5f0', 'borderRadius': '8px', 'border': '1px solid #d1e0d1', 'minWidth': '0'})

            ], style={
                'display': 'grid',
                'gridTemplateColumns': 'repeat(auto-fit, minmax(300px, 1fr))',
                'gap': '20px',
                'padding': '10px'
            }), 

            # --- 4. SPEZIFISCHER WERT FÜR DIE SUBGRUPPE ---
            html.Div([
                html.Label("Specific Subgroup Value:", style={'color': '#0f3971', 'fontWeight': 'bold', 'fontSize': '18px', 'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif"}),
                dcc.Dropdown(id='filter-category-dropdown', placeholder="Select a variable above...", style={'fontFamily': "Calibri, Candara, Segoe UI, Optima, Arial, sans-serif", 'fontSize': '16px'})
            ], id='category-container', style={'padding': '15px', 'minWidth': '0'}), 

        ], style={
            'padding': '20px', 
            'backgroundColor': 'white',       
            'borderRadius': '10px',           
            'border': '2px solid #0f3971',    
            'marginBottom': '20px'            
        }),
        
        # --- 5. VISUALISIERUNGSTYP (Diagrammart) ---
        html.Div(id='viz-type-container', children=[
            html.Label("Visualization Type:", style={'color': '#0f3971','fontWeight': 'bold', 'marginTop': '15px'}),
            dcc.RadioItems(
                id='chart-type-selector',
                options=[], 
                value='',   
                labelStyle={'display': 'inline-block', 'marginRight': '10px'}
            )
        ], style={'padding': '10px'}),

        html.Hr(),

        # --- 6. AKTIONS-BUTTONS ---
        html.Div([
            
            # Button 1: Diagramm generieren (Blau)
            html.Button('▶ GENERATE CHART', 
                        id='generate-btn',
                        n_clicks=0,
                        style={
                            'backgroundColor': '#0f3971',         
                            'color': 'white',
                            'border': 'none',
                            'padding': '15px',
                            'fontSize': '16px',
                            'fontWeight': 'bold',
                            'borderRadius': '5px',
                            'cursor': 'pointer',
                            'flex': '1',
                            'fontFamily': "Calibri, sans-serif",
                            'boxShadow': '0 2px 4px rgba(0,0,0,0.2)',
                            'display': 'flex',
                            'justifyContent': 'center',
                            'alignItems': 'center'
                        }),

            # Button 2: Als PDF speichern (Grau)
            html.Button('▼ SAVE AS PDF', 
                        id='btn-pdf', 
                        n_clicks=0,
                        style={
                            'backgroundColor': '#7f8c8d',         
                            'color': 'white',
                            'border': 'none',
                            'padding': '15px',
                            'fontSize': '16px',
                            'fontWeight': 'bold',
                            'borderRadius': '5px',
                            'cursor': 'pointer',
                            'flex': '1',
                            'fontFamily': "Calibri, sans-serif",
                            'boxShadow': '0 2px 4px rgba(0,0,0,0.2)',
                            'display': 'flex',
                            'justifyContent': 'center',
                            'alignItems': 'center'
                        }),

            # Button 3: Alle Diagramme löschen (Rot)
            html.Button('☒ CLEAR ALL GRAPHS', 
                        id='clear-btn', 
                        n_clicks=0,
                        style={
                            'backgroundColor': '#ef312d',         
                            'color': 'white',
                            'border': 'none',
                            'padding': '15px',
                            'fontSize': '16px',
                            'fontWeight': 'bold',
                            'borderRadius': '5px',
                            'cursor': 'pointer',
                            'flex': '1',
                            'fontFamily': "Calibri, sans-serif",
                            'boxShadow': '0 2px 4px rgba(0,0,0,0.2)',
                            'display': 'flex',
                            'justifyContent': 'center',
                            'alignItems': 'center'
                        })

        ], 
        style={
            'display': 'flex',
            'gap': '20px',
            'width': '100%',
            'marginTop': '20px', 
            'marginBottom': '40px'
        }),

        # Versteckter Output für den PDF-Export-Aufruf
        html.Div(id='dummy-output-pdf', style={'display': 'none'}),

        # --- AUSGABEBEREICH FÜR DIE GENERIERTEN DIAGRAMME ---
        html.Div(id='graphs-container', children=[], style={'padding': '10px'}),

    ], style={
        # Styling für den Haupt-Container (Zentrierung und Breite)
        'width': '50%',               
        'minWidth': '700px',          
        'maxWidth': '1200px',         
        'margin': '0 auto',           
        'backgroundColor': '#ffffff', 
        'padding': '40px',
        'borderRadius': '12px',       
        'boxShadow': '0 4px 15px rgba(0,0,0,0.08)' 
    })

], style={
    # Hintergrundstil der gesamten Seite
    'backgroundColor': '#f0f2f5',     
    'minHeight': '100vh',             
    'paddingTop': '40px',             
    'paddingBottom': '40px',          
    'fontFamily': 'Arial'
})


# ==============================================================================
# 3. INTERAKTIVITÄT (CALLBACKS)
# ==============================================================================

# Callback: Steuert die Sichtbarkeit der SNOMED-Optionen für die Hauptvariable
@app.callback(
    Output('snomed-options-container', 'style'),
    Input('main-variable-dropdown', 'value')
)
def toggle_snomed_visibility(selected_var):
    if not selected_var:
        return {'display': 'none'}
        
    target_id = analyzer.get_id_by_name(selected_var)
    # Zeigt das Menü nur, wenn die Variable eine SNOMED-Variable ist
    if str(target_id) in analyzer.snomed_vars:
        return {'display': 'block', 'padding': '10px', 'backgroundColor': '#e8f4f8', 'borderRadius': '5px', 'marginTop': '10px'}
    
    return {'display': 'none'}

# Callback: Steuert die Sichtbarkeit der SNOMED-Optionen für die Subgruppen-Variable
@app.callback(
    Output('snomed-options-container-filter', 'style'),
    Input('filter-variable-dropdown', 'value')
)
def toggle_snomed_visibility_filter(selected_var):
    if not selected_var:
        return {'display': 'none'}
        
    target_id = analyzer.get_id_by_name(selected_var)
    if str(target_id) in analyzer.snomed_vars:
        return {'display': 'block', 'padding': '10px', 'backgroundColor': '#fff5f0', 'borderRadius': '5px', 'marginTop': '10px'}
    
    return {'display': 'none'}

# Callback: Aktualisiert die interne Logik, wenn der Nutzer den SNOMED-Modus (Krankheit/Ort) ändert
@app.callback(
    Output('snomed-options-container', 'data-updated'), 
    Input('snomed-mode-selector', 'value'),
    State('main-variable-dropdown', 'value'), 
    prevent_initial_call=True
)
def apply_snomed_mode(selected_mode, main_var_name):
    if main_var_name:
        var_id = analyzer.get_id_by_name(main_var_name)
        analyzer.set_snomed_mode(var_id, selected_mode)
        
    return True

# Callback: Füllt das Dropdown der Hauptvariable basierend auf dem gewählten Formular und Analysemodus
@app.callback(
    [Output('main-variable-dropdown', 'options'),
     Output('main-variable-dropdown', 'value')], 
    [Input('main-form-id', 'value'),
     Input('analysis-mode', 'value')],           
    State('main-variable-dropdown', 'value')     
)
def update_main_vars(form_id, mode, current_val):
    vars_list = analyzer.get_vars_by_form(form_id)
    
    options = []
    valid_values = [] 
    
    for v in vars_list:
        target_id = analyzer.get_id_by_name(v)
        is_numeric = analyzer.is_numeric_variable(target_id)
        
        # Methodische Filterung: Im Längsschnittmodus keine numerischen, im Korrelationsmodus keine kategorialen Variablen
        if mode == 'long' and is_numeric:
            continue
        if mode == 'corr' and not is_numeric:
            continue
            
        valid_values.append(v)
        options.append({
            'label': html.Div(
                [v], 
                style={
                    'overflow': 'hidden', 
                    'textOverflow': 'ellipsis', 
                    'whiteSpace': 'nowrap'
                },
                title=v 
            ),
            'value': v
        })
        
    # Entfernt den aktuellen Wert, falls er durch einen Modus-Wechsel ungültig wurde
    new_val = current_val if current_val in valid_values else None
    
    return options, new_val

# Callback: Füllt das Dropdown der Subgruppen-Variable
@app.callback(
    [Output('filter-variable-dropdown', 'options'),
     Output('filter-variable-dropdown', 'value')], 
    [Input('filter-form-id', 'value'),
     Input('analysis-mode', 'value')],             
    State('filter-variable-dropdown', 'value')     
)
def update_filter_vars(form_id, mode, current_val):
    if not form_id:
        return [], None
        
    vars_list = analyzer.get_vars_by_form(form_id)
    options = []
    valid_values = []
    
    for v in vars_list:
        target_id = analyzer.get_id_by_name(v)
        is_numeric = analyzer.is_numeric_variable(target_id)
        
        if mode == 'long' and is_numeric:
            continue
        if mode == 'corr' and not is_numeric:
            continue
            
        valid_values.append(v)
        options.append({
            'label': html.Div(
                [v], 
                style={
                    'overflow': 'hidden', 
                    'textOverflow': 'ellipsis', 
                    'whiteSpace': 'nowrap'
                }
            ),
            'value': v,
            'title': v  
        })
        
    new_val = current_val if current_val in valid_values else None
    
    return options, new_val

# Callback: Steuert die Sichtbarkeit des Diagramm-Typs und des Subgruppen-Wertes je nach Modus
@app.callback(
    [Output('viz-type-container', 'style'),
     Output('category-container', 'style')],
    Input('analysis-mode', 'value')
)
def toggle_containers(mode):
    # Verbirgt den Diagramm-Wahlschalter bei Verlaufs- und Korrelationsanalysen (da fest vorgegeben)
    viz_style = {'display': 'none'} if mode in ['long', 'corr'] else {'display': 'block', 'padding': '10px'}
    
    # Versteckt die Subgruppen-Auswahl nur im Korrelationsmodus
    cat_style = {'display': 'none'} if mode == 'corr' else {'padding': '15px', 'minWidth': '0'}
    
    return viz_style, cat_style

# Callback: Passt die verfügbaren Diagrammtypen dynamisch an den Datentyp der Hauptvariable an
@app.callback(
    [Output('chart-type-selector', 'options'),
     Output('chart-type-selector', 'value')],
    [Input('main-variable-dropdown', 'value'),
     Input('analysis-mode', 'value')]
)
def sync_menu_options(selected_var_name, mode):
    if mode == 'long':
        return [], '' # Wird bei longitudinalen Verläufen nicht benötigt
    
    target_id = analyzer.get_id_by_name(selected_var_name)
    if analyzer.is_numeric_variable(target_id):
        return [{'label': 'Histogram', 'value': 'hist'}, {'label': 'Boxplot', 'value': 'box'}], 'hist'
    return [{'label': 'Pie/Donut', 'value': 'pie'}, {'label': 'Standard Bar', 'value': 'bar'}, {'label': 'Stacked Bar', 'value': 'stacked'}], 'bar'

# Callback: Lädt die spezifischen Werte einer Subgruppe (z.B. "Männlich", "Weiblich" bei Geschlecht)
@app.callback(
    Output('filter-category-dropdown', 'options'),
    [Input('filter-variable-dropdown', 'value'),
     Input('snomed-mode-selector-filter', 'value')] 
)
def set_filter_options(var_name, snomed_mode):
    if not var_name: return []
    f_id = analyzer.get_id_by_name(var_name)
    if not f_id: return []
    
    # Wendet den SNOMED-Modus an, bevor die Werte geladen werden
    if str(f_id) in analyzer.snomed_vars:
        analyzer.set_snomed_mode(f_id, snomed_mode)
    
    # Filtert die Werte sicher als Strings
    mask = analyzer.df['source_id'].astype(str) == str(f_id)
    raw_vals = analyzer.df[mask]['source_value'].dropna().unique()
    
    _, mapping = analyzer.get_metadata(f_id)
    
    options = []
    for v in raw_vals:
        
        # Sicherheitsfilter: Überspringt Werte, die nicht im Mapping-Wörterbuch (Codebook) gefunden wurden
        if mapping and str(v) not in mapping:
            continue
            
        # Ermittelt den menschenlesbaren Bezeichner der Kategorie
        val_map = mapping.get(str(v), v)
        if isinstance(val_map, dict):
            label_text = str(val_map.get('term', val_map))
        else:
            label_text = str(val_map)
        
        options.append({
            'label': html.Div(
                [label_text], 
                style={
                    'overflow': 'hidden', 
                    'textOverflow': 'ellipsis', 
                    'whiteSpace': 'nowrap'
                }
            ),
            'value': str(v),
            'title': label_text 
        })
    return options

# ==============================================================================
# 4. HAUPT-CALLBACK ZUR GENERIERUNG DER DIAGRAMME UND TABELLEN
# ==============================================================================
@app.callback(
    Output('graphs-container', 'children'),
    [Input('generate-btn', 'n_clicks'),
     Input('clear-btn', 'n_clicks'),
     Input({'type': 'delete-graph', 'index': dash.ALL}, 'n_clicks')],
    [State('analysis-mode', 'value'),
     State('main-variable-dropdown', 'value'),
     State('chart-type-selector', 'value'),
     State('hospital-dropdown', 'value'),
     State('filter-variable-dropdown', 'value'),
     State('filter-category-dropdown', 'value'),
     State('date-picker-range', 'start_date'),
     State('date-picker-range', 'end_date'),
     State('snomed-mode-selector', 'value'),         
     State('snomed-mode-selector-filter', 'value'),  
     State('graphs-container', 'children')]
)
def update_dashboard(gen_clicks, clear_clicks, delete_clicks, mode, selected_var, selected_chart, 
                    selected_hospital, filter_var, filter_cat, 
                    start_date, end_date, snomed_main, snomed_filter, existing_children):
        
    ctx = dash.callback_context
    if not ctx.triggered:
        return existing_children or []
    
    trigger_id = ctx.triggered[0]['prop_id']

    # --- LOGIK ZUM LÖSCHEN ALLER DIAGRAMME ---
    if 'clear-btn' in trigger_id:
        return []

    # --- LOGIK ZUM LÖSCHEN EINES EINZELNEN DIAGRAMMS (Das "X") ---
    if 'delete-graph' in trigger_id:
        import json
        prop_id_str = trigger_id.split('.')[0]
        click_data = json.loads(prop_id_str)
        deleted_index = click_data['index']

        # Filtern und physisches Löschen des ausgewählten Diagramms aus der Benutzeroberfläche
        if existing_children:
            updated_children = [
                child for child in existing_children
                if child.get('props', {}).get('id', {}).get('index') != deleted_index
            ]
            return updated_children
        return []

    # --- LOGIK ZUM GENERIEREN EINES NEUEN DIAGRAMMS ---
    if 'generate-btn' in trigger_id:
        if not gen_clicks or not selected_var:
            return existing_children or []

        # 0. SNOMED-Konfiguration für die Anfrage anwenden
        m_id = analyzer.get_id_by_name(selected_var)
        if str(m_id) in analyzer.snomed_vars:
            analyzer.set_snomed_mode(m_id, snomed_main)

        if filter_var:
            f_id = analyzer.get_id_by_name(filter_var)
            if str(f_id) in analyzer.snomed_vars:
                analyzer.set_snomed_mode(f_id, snomed_filter)

        # 1. DATENFILTERUNG (Krankenhaus und Zeitraum)
        df_filtered = analyzer.df.copy()
        
        if selected_hospital != 'all' and selected_hospital is not None:
            df_filtered = df_filtered[df_filtered['Location'] == selected_hospital]

        # Datumsfilterung (inklusive leerer Werte/NaT zur Fehlerprävention)
        if start_date and end_date:
            s_date = pd.to_datetime(start_date)
            e_date = pd.to_datetime(end_date)
            df_filtered = df_filtered[
                ((df_filtered['Episode_Date'] >= s_date) & (df_filtered['Episode_Date'] <= e_date)) |
                (df_filtered['Episode_Date'].isna())
            ]

        # Drill-Down Filterung (Wenn eine Variable auf eine spezifische Kategorie begrenzt wird)
        if filter_var and filter_cat:
            f_id = analyzer.get_id_by_name(filter_var)
            pids_matching = analyzer.df[
                (analyzer.df['source_id'] == f_id) & 
                (analyzer.df['source_value'].astype(str) == filter_cat)
            ]['PID'].unique()
            df_filtered = df_filtered[df_filtered['PID'].isin(pids_matching)]

        # 2. ERSTELLUNG DER PLOTLY-GRAFIK (Figure)
        target_id = analyzer.get_id_by_name(selected_var)
        subtitle = ""

        if mode == 'long':
            new_fig = analyzer.get_longitudinal_plot(target_id, df_input=df_filtered)
            subtitle = f"MODE: Longitudinal | Hospital: {selected_hospital}"

        elif mode == 'corr':  
            if not filter_var:
                return existing_children or [] # Korrelation erfordert zwingend zwei Variablen
            id_y = analyzer.get_id_by_name(filter_var)
            new_fig = analyzer.get_correlation_plot(target_id, id_y, df_input=df_filtered)
            subtitle = f"MODE: Correlation | X: {selected_var} | Y: {filter_var} | Hosp: {selected_hospital}"

        else:
            # Fall A: Aufteilung (Vergleich) -> Variable ausgewählt, aber OHNE spezifische Kategorie
            if filter_var and not filter_cat:
                subgroup_id = analyzer.get_id_by_name(filter_var)
                new_fig = analyzer.get_figure_by_name(
                    target_id, 
                    selected_chart, 
                    df_input=df_filtered,
                    split_by=subgroup_id  # Löst die vergleichende Grafik (z.B. gruppierte Balken) aus
                )
                subtitle = f"MODE: Cross-sectional | Comparison: {filter_var}"
            
            # Fall B: Spezifischer Filter -> Variable UND definierte Kategorie ausgewählt
            elif filter_var and filter_cat:
                new_fig = analyzer.get_figure_by_name(target_id, selected_chart, df_input=df_filtered)
                subtitle = f"MODE: Cross-sectional | Filter: {filter_var} = {filter_cat}"
            
            # Fall C: Einfache Analyse -> Ohne zusätzliche Subgruppen-Filter
            else:
                new_fig = analyzer.get_figure_by_name(target_id, selected_chart, df_input=df_filtered)
                subtitle = f"MODE: Cross-sectional"

            subtitle += f" | Hospital: {selected_hospital}"

        # Datumsinformationen formatieren und dem automatisierten Untertitel hinzufügen
        if start_date and end_date:
            start_pretty = pd.to_datetime(start_date).strftime('%d.%m.%Y')
            end_pretty = pd.to_datetime(end_date).strftime('%d.%m.%Y')
            subtitle += f" | Period: {start_pretty} to {end_pretty}"


        # ==============================================================================
        # 3. GENERIERUNG DER STATISTISCHEN ZUSAMMENFASSUNGSTABELLE
        # ==============================================================================
        if mode == 'corr':
            id_y = analyzer.get_id_by_name(filter_var)
            df_summary = analyzer.get_correlation_table(target_id, id_y, df_input=df_filtered)
        elif filter_var and not filter_cat and mode != 'long':
            filter_id_for_table = analyzer.get_id_by_name(filter_var)
            df_summary = analyzer.get_contingency_table(target_id, filter_id_for_table, df_input=df_filtered)
            df_summary.reset_index(inplace=True)
        else:
            df_summary = analyzer.get_summary_table(target_id, chart_type=selected_chart, df_input=df_filtered)

        # UI-Formatierung: Kombinieren der Kopfzellen für eine übersichtliche Tabellenstruktur
        header_superior = f"Variable: {selected_var} | {subtitle}"
        
        table_columns = [{"name": [header_superior, str(col_name)], "id": str(col_name)} for col_name in df_summary.columns]

        # Das visuelle Tabellen-Element (DataTable) erzeugen
        table_visual = dash_table.DataTable(
            data=df_summary.to_dict('records'),
            columns=table_columns,
            merge_duplicate_headers=True,  
            export_format='csv',       
            export_headers='display',  
            css=[{
                'selector': '.dash-spreadsheet-menu',
                'rule': 'display: flex; justify-content: flex-end; margin-bottom: 5px;'
            }],
            style_header={
                'backgroundColor': '#f2f2f2', 
                'fontWeight': 'bold',
                'border': '1px solid #ddd',
                'whiteSpace': 'normal',
                'height': 'auto',
                'textAlign': 'center' 
            },
            style_cell={
                'textAlign': 'center',
                'padding': '10px',
                'fontFamily': 'Arial, sans-serif'
            },
            style_data_conditional=[
                {
                    'if': {'row_index': 'odd'},
                    'backgroundColor': 'rgb(248, 248, 248)'
                }
            ],
            style_table={'overflowX': 'auto', 'marginTop': '10px'}
        )


        # ==============================================================================
        # 4. ERSTELLUNG DER VISUELLEN KARTE (Card)
        # ==============================================================================
        new_graph_card = html.Div([
            
            # Löschen-Button (X)
            html.Button("X", 
                id={'type': 'delete-graph', 'index': gen_clicks},
                style={'float': 'right', 'backgroundColor': '#ff4d4d', 'color': 'white', 'border': 'none', 'borderRadius': '3px', 'padding': '2px 8px'}
            ),
            
            # Automatisierte Titel für Transparenz (gemäß Anforderung FA6)
            html.H5(f"{selected_var}", style={'color': '#2c3e50', 'fontWeight': 'bold', 'marginBottom': '0px'}),
            html.P(subtitle, style={'color': '#7f8c8d', 'fontSize': '14px'}),
            
            # Die eigentliche Plotly-Grafik
            dcc.Graph(figure=new_fig, style={'minHeight': '450px'}), 
            
            # Aufklappbare Tabelle (Details)
            html.Details([
                html.Summary("View Data Table", 
                             style={'cursor': 'pointer', 'color': '#2980b9', 'fontWeight': 'bold'}),
                html.Div([
                    table_visual
                ], style={'padding': '10px', 'backgroundColor': '#f9f9f9', 'borderRadius': '4px'})
            ], style={'marginTop': '10px'}),
            
            html.Hr(style={'borderTop': '2px solid #eee'})
        ], 
        # Zuweisung einer ID und Klasse für den PDF-Export und die Lösch-Funktion
        id={'type': 'graph-card', 'index': gen_clicks},
        className='graph-card',   
        style={'backgroundColor': 'white', 'padding': '20px', 'marginBottom': '20px', 'borderRadius': '8px', 'boxShadow': '0 4px 6px rgba(0,0,0,0.1)'}
        )

        # 5. RÜCKGABE DER NEUEN ANSICHT (Neue Diagramme erscheinen immer oben)
        updated_children = [new_graph_card] + (existing_children or [])
        return updated_children

    return existing_children or []

# ==============================================================================
# CLIENTSIDE CALLBACK FÜR DEN PDF EXPORT
# ==============================================================================
# Nutzt die in den Browser integrierte Druckfunktion für einen unkomplizierten Export
app.clientside_callback(
    """
    function(n_clicks) {
        if (n_clicks > 0) {
            window.print();
        }
        return "";
    }
    """,
    Output('dummy-output-pdf', 'children'),
    Input('btn-pdf', 'n_clicks')
)

if __name__ == '__main__':
    app.run(debug=True, use_reloader=False, port=8050)