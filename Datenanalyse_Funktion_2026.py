import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
import re
import json

class TransfusionAnalyzerDash:
    
    def __init__(self, data_path, dict_path, codebook_path, patients_path, episodes_path, snomed_path=None):
        """
        Initialisiert die Pipeline zur Analyse der medizinischen Registerdaten.
        
        :param data_path: Pfad zur longitudinalen CSV-Datei (Long-Format)
        :param dict_path: Pfad zum Data Dictionary (Variablenbeschreibungen)
        :param codebook_path: Pfad zum Codebook (Kategorien-Mapping)
        :param patients_path: Pfad zur CSV mit Patienten- und Krankenhausdaten
        :param episodes_path: Pfad zur Episoden-CSV-Datei
        :param snomed_path: Optionaler Pfad zur lokalen SNOMED CT JSON-Datei
        """
        
        # Einlesen und Speichern der Hauptdateien
        # self.df, self.dictionary und self.codebook bleiben als Objekteigenschaften im Speicher.
        # df_patients und df_episodes werden nur temporär für den initialen Merge benötigt.
        self.df = pd.read_csv(data_path, sep=';', quotechar='"')
        self.dictionary = pd.read_csv(dict_path, sep=';', quotechar='"')
        self.codebook = pd.read_csv(codebook_path, sep=';', quotechar='"')
        df_patients = pd.read_csv(patients_path, sep=';', quotechar='"')
        df_episodes = pd.read_csv(episodes_path, sep=';', quotechar='"')
        
        self.dictionary['unique_id'] = self.dictionary['unique_id'].astype(str).str.strip()
        
        # Festlegung der Corporate Colors (Farbschema für die Visualisierungen)
        self.corporate_colors = [
            '#a50026', # 1. Dunkelrot
            '#d73027', # 2. Rot
            '#f46d43', # 3. Orange-Rot
            '#fdae61', # 4. Orange
            '#fee090', # 5. Gelb-Orange
            '#ffffbf', # 6. Hellgelb
            '#e0f3f8', # 7. Sehr helles Blau
            '#abd9e9', # 8. Hellblau
            '#74add1', # 9. Mittelblau
            '#4575b4', # 10. Blau
            '#313695', # 11. Dunkelblau
            '#b3b3b3'  # 12. Grau (Sonstiges)
        ]

        # ==========================================
        # SNOMED CT INITIALISIERUNG
        # ==========================================
        self.snomed_dict_term = {}      
        self.snomed_dict_location = {}  
        self.snomed_modes = {}

        if snomed_path:
            try:
                with open(snomed_path, 'r', encoding='utf-8') as f:
                    master_graph = json.load(f)
                    for cid, data in master_graph.items():
                        # Speichern des normalen Bezeichners (Krankheit/Befund)
                        self.snomed_dict_term[str(cid).strip()] = data.get('term', str(cid))
                        
                        # Suche nach der anatomischen Lokalisation (Anatomical Site)
                        location_found = False
                        relationships = data.get('raw_data', {}).get('concept', {}).get('relationships', [])
                        for rel in relationships:
                            if str(rel.get('type', {}).get('id')) == "363698007":
                                self.snomed_dict_location[str(cid).strip()] = rel.get('target', {}).get('pt', {}).get('term')
                                location_found = True
                                break
                        
                        # Warnung speichern, falls keine Lokalisation hinterlegt ist
                        if not location_found:
                            self.snomed_dict_location[str(cid).strip()] = f"⚠ No anatomical site (Code: {cid})"
            except Exception as e:
                print(f"Fehler beim Laden der SNOMED-Datei: {e}")
                
        # --- SNOMED-VARIABLEN DEFINIEREN ---
        # IDs werden hier zentralisiert, um sie im gesamten Skript flexibel zu nutzen
        self.snomed_vars = ['X_433_0_5', 'X_433_0_6', 'X_433_0_9', 'X_433_0_10']
        
        # ==========================================
        # DATENBEREINIGUNG & MERGE
        # ==========================================
        # Umwandlung der PID in Strings, Entfernen von Nachkommastellen (.0) sowie überflüssigen Leer-/Anführungszeichen
        for df_temp in [self.df, df_patients, df_episodes]:
            df_temp['PID'] = df_temp['PID'].astype(str).str.replace(r'\.0$', '', regex=True).str.replace('"', '').str.strip()
        
        # Ermittlung der eindeutigen Patientenanzahl für das Dashboard
        self.total_patients_count = df_patients['PID'].nunique()
        
        # Identische Bereinigung für die Episoden-IDs
        for df_temp in [self.df, df_episodes]:
            df_temp['Episode'] = df_temp['Episode'].astype(str).str.replace(r'\.0$', '', regex=True).str.replace('"', '').str.strip()
        
        # Umwandlung der Datumsspalte (Text zu pd.datetime)
        # 1. Versuch: Format mit Schrägstrichen lesen (z.B. 10/05/2024)
        date_format_1 = pd.to_datetime(df_episodes['Episode_Date'], format='%d/%m/%Y', errors='coerce')
        # 2. Versuch: ISO-Format mit Bindestrichen lesen (z.B. 2025-01-22)
        date_format_2 = pd.to_datetime(df_episodes['Episode_Date'], format='ISO8601', errors='coerce')
        # Kombination: Falls das erste fehlschlägt, wird das zweite genutzt
        df_episodes['Episode_Date'] = date_format_1.fillna(date_format_2)

        # Zusammenführen (Merge) der Tabellen anhand von PID und Episode (Left Join)
        self.df = pd.merge(self.df, df_patients[['PID', 'Location']], on='PID', how='left')
        self.df['Location'] = self.df['Location'].fillna('Unknown')
        self.df = pd.merge(
            self.df, 
            df_episodes[['PID', 'Episode', 'Episode_Date', 'Episode_Description']], 
            on=['PID', 'Episode'], 
            how='left'
        )
        
        # Initialisierung des internen Übersetzungs-Wörterbuchs (Name zu ID)
        self.name_to_id = {}
        self.get_available_variables()

    def set_snomed_mode(self, var_id, mode):
        """
        Speichert den SNOMED-Anzeigemodus (Krankheit oder Anatomie) individuell für JEDE Variable.
        """
        if mode in ['term', 'location'] and var_id:
            self.snomed_modes[str(var_id)] = mode

    def get_available_variables(self):
        """
        Baut eine Übersetzungstabelle aller medizinischen Variablen für die Dropdown-Menüs auf.
        Berücksichtigt zusätzliche Definitionen in Klammern, um gleichnamige Variablen zu unterscheiden.
        """
        self.name_to_id = {} 
        
        for _, row in self.dictionary.iterrows():
            base_name = str(row['dataelement_designation_de']).strip()
            definition = str(row['dataelement_definition_de']).strip()
            uid = str(row['unique_id'])
            
            # Suche nach zusätzlichen Inhalten in der Definition (in Klammern)
            parenthesis_content = re.findall(r'\((.*?)\)', definition)
            
            if parenthesis_content:
                extra_info = parenthesis_content[0].strip()
                clean_name = base_name if "(" in base_name else f"{base_name} ({extra_info})"
            else:
                clean_name = base_name
            
            self.name_to_id[clean_name] = uid
            
        return sorted(list(self.name_to_id.keys()))

    def get_id_by_name(self, user_selection):
        """
        Findet die entsprechende interne ID basierend auf dem vom Nutzer gewählten Variablen-Namen.
        """
        if not user_selection: return None
        return self.name_to_id.get(user_selection)

    def get_metadata(self, target_id):
        """
        Wandelt IDs in Klartext um und liefert das entsprechende Kategorien-Mapping aus dem Codebook oder SNOMED.
        """
        try:
            var_name = self.dictionary.loc[self.dictionary['unique_id'] == target_id, 
                                           'dataelement_designation_de'].values[0]
            
            # --- UNABHÄNGIGE SNOMED-LOGIK ---
            if str(target_id) in self.snomed_vars:
                # Prüft den spezifischen Modus für DIESE Variable (Standard: 'term')
                mode = self.snomed_modes.get(str(target_id), 'term')
                
                if mode == 'location':
                    mapping = self.snomed_dict_location
                    var_name = f"{var_name} (Location)"
                else:
                    mapping = self.snomed_dict_term
                    var_name = f"{var_name} (Disease)"
                return var_name, mapping

            # --- STANDARD CODEBOOK-LOGIK ---
            values_map = self.codebook[self.codebook['unique_id'] == target_id]
            mapping = dict(zip(values_map['pv_value'].astype(str), 
                               values_map['pv_designation_de']))
            return var_name, mapping
            
        except IndexError:
            return None, None
        
    def is_numeric_variable(self, target_id):
        """
        Prüft anhand des Data Dictionaries, ob eine Variable metrisch (numerisch) ist.
        """
        target_id_str = str(target_id)
        
        # MANUELLE AUSNAHME: SNOMED-Variablen sind immer kategorisch
        if target_id_str in self.snomed_vars:
            return False

        mask = self.dictionary['unique_id'].astype(str) == target_id_str
        row = self.dictionary[mask]

        if not row.empty:
            data_type = str(row['datatype'].values[0]).upper()
            numeric_types = ['INTEGER', 'FLOAT', 'DECIMAL', 'NUMBER']
            is_numeric = any(t in data_type for t in numeric_types)
            
            if is_numeric:
                return True
        
        return False
        
    def get_longitudinal_plot(self, target_id, df_input=None):
        """
        Generiert ein Verlaufsdiagramm (Stacked Bar) über die Episoden für kategoriale Variablen.
        """
        df_to_use = df_input if df_input is not None else self.df
        name, mapping = self.get_metadata(target_id)
        
        universal_color_map = self.get_universal_color_map(target_id, mapping)
        df_var = df_to_use[df_to_use['source_id'] == target_id].copy()
        
        # --- SICHERHEITSNETZ (Fallback) ---
        if self.is_numeric_variable(target_id):
            # Falls hier eine numerische Variable aufgerufen wird, zeigen wir einen Hinweis
            return go.Figure().update_layout(
                title=f"<b>{name.upper()}</b>",
                annotations=[dict(
                    text="Numeric variables are not shown<br>in Longitudinal mode.", 
                    showarrow=False, font_size=18, font_color="#ef312d"
                )],
                plot_bgcolor='rgba(0,0,0,0)'
            )
            
        else:
            # Für kategoriale Variablen: Gestapelte Balken pro Episode
            if mapping:
                def get_clean_label(x):
                    val = mapping.get(str(x))
                    if isinstance(val, dict): return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                df_var['clean_val'] = df_var['source_value'].astype(str).map(get_clean_label)
            else:
                df_var['clean_val'] = df_var['source_value']
            
            # Bereinigung von Nullwerten
            df_var = df_var.dropna(subset=['clean_val', 'Episode'])
            
            if df_var.empty:
                return go.Figure().update_layout(title=f"No data for {name}")
                
            n_total = len(df_var)
                
            # Zählen der Häufigkeiten pro Episode
            counts = df_var.groupby(['Episode', 'clean_val']).size().reset_index(name='n')
            # Umwandlung in relative Prozentsätze pro Episode
            counts['percentage'] = counts.groupby('Episode')['n'].transform(lambda x: (x / x.sum()) * 100)
            episode_totals = counts.groupby('Episode')['n'].sum().reset_index()
            
            fig = px.bar(counts, x='Episode', y='percentage', color='clean_val',
                         title=f"<b>{name.upper()}</b> (n={n_total})",
                         labels={'percentage': '% of Patients', 'clean_val': 'Category', 'Episode': 'Episode'},
                         barmode='stack',
                         color_discrete_map=universal_color_map)
            
            # Unsichtbarer Scatter-Plot, um die Gesamtanzahl (n) über den Balken anzuzeigen
            fig.add_trace(go.Scatter(
                x=episode_totals['Episode'], 
                y=[105] * len(episode_totals),  
                text=episode_totals['n'].apply(lambda x: f"<b>n={int(x)}</b>"),
                mode='text', 
                showlegend=False, 
                textfont=dict(color='black', size=14, family='Arial'),
                hoverinfo='skip' 
            ))

        fig.update_layout(
            plot_bgcolor='rgba(0,0,0,0)',
            # Legende nach unten verschieben, damit sie das Diagramm nicht stört
            legend=dict(orientation="h", yanchor="top", y=-0.3, xanchor="center", x=0.5, title_text=""),
            margin=dict(l=20, r=20, t=80, b=100),
            # Y-Achse erweitern, damit der Text nicht abgeschnitten wird
            yaxis=dict(range=[0, 115]),
            # Erzwingen, dass die Episoden als Kategorien (nicht als stetige Zahlen) behandelt werden
            xaxis=dict(type='category')
        )
        return fig

    def get_vars_by_form(self, form_id):
        """
        Filtert die Variablen basierend auf der ausgewählten Formular-ID.
        """
        mask = self.dictionary['form_id'].astype(str) == str(form_id)
        valid_uids = self.dictionary[mask]['unique_id'].astype(str).tolist()
    
        form_names = []
        for name, uid in self.name_to_id.items():
            if uid in valid_uids:
                form_names.append(name)
                
        return sorted(form_names)

    def get_universal_color_map(self, target_id, mapping=None):
        """
        Erstellt ein festes, universelles Farbwörterbuch für die Ausprägungen einer Variable, 
        damit dieselbe Kategorie über alle Diagramme hinweg immer dieselbe Farbe behält.
        """
        all_raw_values = self.df[self.df['source_id'] == target_id]['source_value'].str.strip().dropna().unique()
        
        all_clean_labels = set()
        if mapping:
            for val in all_raw_values:
                if str(val) in mapping:
                    m_val = mapping.get(str(val))
                    if isinstance(m_val, dict):
                        label = m_val.get('term') or m_val.get('display') or m_val.get('name') or str(m_val)
                    else:
                        label = m_val
                    all_clean_labels.add(str(label))
        else:
            all_clean_labels = set(str(v) for v in all_raw_values)
            
        sorted_labels = sorted(list(all_clean_labels))
        return {cat: self.corporate_colors[i % len(self.corporate_colors)] for i, cat in enumerate(sorted_labels)}

    def get_plotly_bar(self, target_id, df_input=None, split_by=None):
        """
        Erstellt ein klassisches oder gruppiertes Balkendiagramm.
        """
        df_to_use = df_input if df_input is not None else self.df
        name, mapping = self.get_metadata(target_id)
        if not name: return go.Figure()

        if split_by:
            name_sub, mapping_sub = self.get_metadata(split_by)
            universal_color_map_sub = self.get_universal_color_map(split_by, mapping_sub)
            
            main_data = df_to_use[df_to_use['source_id'] == target_id][['PID', 'source_value']].copy()
            sub_data = df_to_use[df_to_use['source_id'] == split_by][['PID', 'source_value']].copy()
            
            df_merge = main_data.merge(sub_data, on='PID', suffixes=('_main', '_sub'))
            if df_merge.empty: return go.Figure().update_layout(title="No coincident data for this subgroup")
                
            if mapping:
                def get_clean_label_main(x):
                    val = mapping.get(str(x))
                    if isinstance(val, dict): return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                df_merge = df_merge[df_merge['source_value_main'].astype(str).isin(mapping.keys())]
                df_merge['main_label'] = df_merge['source_value_main'].str.strip().map(get_clean_label_main)
            else:
                df_merge['main_label'] = df_merge['source_value_main']
                
            if mapping_sub:
                def get_clean_label_sub(x):
                    val = mapping_sub.get(str(x))
                    if isinstance(val, dict): return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                df_merge = df_merge[df_merge['source_value_sub'].astype(str).isin(mapping_sub.keys())]
                df_merge['sub_label'] = df_merge['source_value_sub'].str.strip().map(get_clean_label_sub)
            else:
                df_merge['sub_label'] = df_merge['source_value_sub']
            
            df_merge['sub_label'] = df_merge['sub_label'].astype(str)
            df_merge['main_label'] = df_merge['main_label'].astype(str)

            counts = df_merge.groupby(['main_label', 'sub_label']).size().reset_index(name='Count')
            n_total = counts['Count'].sum()

            fig = px.bar(
                counts, x='main_label', y='Count', color='sub_label', barmode='group',     
                title=f"<b>{name.upper()}</b> sorted by {name_sub} (n={n_total})",
                labels={'main_label': 'Category', 'Count': 'Count', 'sub_label': name_sub},
                text='Count', color_discrete_map=universal_color_map_sub
            )
            fig.update_layout(showlegend=True)

        else: 
            universal_color_map_main = self.get_universal_color_map(target_id, mapping)
            raw_data = df_to_use[df_to_use['source_id'] == target_id]['source_value'].str.strip()
            
            if mapping:
                def get_clean_label(x):
                    val = mapping.get(str(x))
                    if isinstance(val, dict): return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                raw_data = raw_data[raw_data.astype(str).isin(mapping.keys())]
                clean_data = raw_data.map(get_clean_label)
            else:
                clean_data = raw_data
                
            counts_df = clean_data.value_counts().rename_axis('Category').reset_index(name='Count')
            counts_df['Category'] = counts_df['Category'].astype(str)
            n_total = counts_df['Count'].sum()

            if counts_df.empty: return go.Figure().update_layout(title=f"No data for {name}", annotations=[dict(text="No Data", showarrow=False, font_size=20)])

            fig = px.bar(
                counts_df, x='Category', y='Count', title=f"<b>{name.upper()}</b> (n={n_total})",
                labels={'Category': 'Category', 'Count': 'Count'}, color='Category',
                text='Count', color_discrete_map=universal_color_map_main
            )
            fig.update_layout(showlegend=False)
        
        # Verhindert, dass der Text abgeschnitten wird, wenn er leicht über den Rand ragt
        fig.update_traces(textposition='outside', cliponaxis=False)
        
        # Ermittlung des höchsten Balkens für dynamische Skalierung
        max_y = counts['Count'].max() if split_by else counts_df['Count'].max()
        
        # 15% zusätzliche Höhe für die Y-Achse, damit die Zahlenbeschriftung Platz hat
        fig.update_layout(
            plot_bgcolor='rgba(0,0,0,0)',
            yaxis=dict(range=[0, max_y * 1.15]),
            margin=dict(t=80) 
        )
        return fig
    
    def format_medical_labels(self, value, n_total):
        """
        Statistische Formatierungsregeln für klinische Reports gemäß Fachliteratur.
        Referenz: Medizinische Statistik (Springer), Seite 107.
        """
        percentage = (value / n_total) * 100
        if n_total < 80:
            return f"{value}<br>/ {n_total}"
        elif 80 <= n_total < 150:
            return f"{value}<br>({percentage:.0f}%)"
        else:
            return f"{value}<br>({percentage:.1f}%)"
    
    def get_plotly_pie(self, target_id, df_input=None, split_by=None):
        """
        Erstellt ein Donut-Diagramm (Pie Chart).
        """
        df_to_use = df_input if df_input is not None else self.df
        name, mapping = self.get_metadata(target_id)
        if not name: return go.Figure()

        universal_color_map = self.get_universal_color_map(target_id, mapping)

        if split_by:
            name_sub, mapping_sub = self.get_metadata(split_by)
            
            main_data = df_to_use[df_to_use['source_id'] == target_id][['PID', 'source_value']].copy()
            sub_data = df_to_use[df_to_use['source_id'] == split_by][['PID', 'source_value']].copy()
            
            df_merge = main_data.merge(sub_data, on='PID', suffixes=('_main', '_sub'))
            if df_merge.empty: return go.Figure().update_layout(title="No coincident data for this subgroup")
                
            if mapping:
                def get_clean_label_main(x):
                    val = mapping.get(str(x))
                    if isinstance(val, dict): return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                df_merge = df_merge[df_merge['source_value_main'].astype(str).isin(mapping.keys())]
                df_merge['main_label'] = df_merge['source_value_main'].str.strip().map(get_clean_label_main)
            else:
                df_merge['main_label'] = df_merge['source_value_main']
                
            if mapping_sub:
                def get_clean_label_sub(x):
                    val = mapping_sub.get(str(x))
                    if isinstance(val, dict): return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                df_merge = df_merge[df_merge['source_value_sub'].astype(str).isin(mapping_sub.keys())]
                df_merge['sub_label'] = df_merge['source_value_sub'].str.strip().map(get_clean_label_sub)
            else:
                df_merge['sub_label'] = df_merge['source_value_sub']
            
            df_merge['sub_label'] = df_merge['sub_label'].astype(str)
            df_merge['main_label'] = df_merge['main_label'].astype(str)

            counts_df = df_merge.groupby(['sub_label', 'main_label']).size().reset_index(name='Count')
            n_total = counts_df['Count'].sum()

            fig = px.pie(
                counts_df, values='Count', names='main_label', facet_col='sub_label', facet_col_wrap=3,        
                title=f"<b>{name.upper()}</b> split by {name_sub} (n={n_total})",
                color='main_label', hole=0.3, color_discrete_map=universal_color_map
            )
            
            fig.for_each_annotation(lambda a: a.update(text=f"<b>{a.text.split('=')[-1]}</b>"))
            fig.update_traces(textinfo='percent', textposition='inside')
            fig.update_layout(plot_bgcolor='rgba(0,0,0,0)', showlegend=True)
            return fig

        else:
            raw_data = df_to_use[df_to_use['source_id'] == target_id]['source_value'].str.strip()
            
            if mapping:
                def get_clean_label(x):
                    val = mapping.get(str(x))
                    if isinstance(val, dict): return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                raw_data = raw_data[raw_data.astype(str).isin(mapping.keys())]
                clean_data = raw_data.map(get_clean_label)
            else:
                clean_data = raw_data

            counts = clean_data.value_counts()
            n_total = counts.sum()

            if counts.empty: return go.Figure().update_layout(title=f"No data for {name}")

            unique_categories = counts.index.astype(str)
            fixed_colors = [universal_color_map.get(cat, '#808080') for cat in unique_categories]
            custom_labels = [self.format_medical_labels(v, n_total) for v in counts.values]

            fig = go.Figure(data=[go.Pie(
                labels=unique_categories, values=counts.values, hole=0.3, text=custom_labels,
                textinfo='text', hoverinfo='label+value+percent', insidetextorientation='horizontal',
                automargin=True, textposition='auto', marker=dict(colors=fixed_colors)
            )])
            
            fig.update_layout(
                title={'text': f"<b>{name.upper()}</b><br><sub>n={n_total}</sub>", 'x': 0.5, 'xanchor': 'center'},
                legend=dict(orientation="v", yanchor="middle", y=0.5, x=1.1),
                margin=dict(t=100, b=50, l=50, r=150), height=450 
            )
            return fig

    def get_plotly_stacked_bar(self, target_id, df_input=None, split_by=None):
        """
        Erstellt ein 100%-gestapeltes Balkendiagramm (horizontal).
        """
        df_to_use = df_input if df_input is not None else self.df
        name, mapping = self.get_metadata(target_id)
        if not name: return go.Figure()

        universal_color_map = self.get_universal_color_map(target_id, mapping)
        fig = go.Figure()

        if split_by:
            name_sub, mapping_sub = self.get_metadata(split_by)
            
            main_data = df_to_use[df_to_use['source_id'] == target_id][['PID', 'source_value']].copy()
            sub_data = df_to_use[df_to_use['source_id'] == split_by][['PID', 'source_value']].copy()
            df_merge = main_data.merge(sub_data, on='PID', suffixes=('_main', '_sub'))
            
            if df_merge.empty: return go.Figure().update_layout(title="No coincident data")

            if mapping:
                def get_clean_label_main(x):
                    val = mapping.get(str(x))
                    if isinstance(val, dict): return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                df_merge = df_merge[df_merge['source_value_main'].astype(str).isin(mapping.keys())]
                df_merge['main_label'] = df_merge['source_value_main'].str.strip().map(get_clean_label_main)
            else:
                df_merge['main_label'] = df_merge['source_value_main']
            
            if mapping_sub:
                def get_clean_label_sub(x):
                    val = mapping_sub.get(str(x))
                    if isinstance(val, dict): return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                df_merge = df_merge[df_merge['source_value_sub'].astype(str).isin(mapping_sub.keys())]
                df_merge['sub_label'] = df_merge['source_value_sub'].str.strip().map(get_clean_label_sub)
            else:
                df_merge['sub_label'] = df_merge['source_value_sub']
            
            df_merge['sub_label'] = df_merge['sub_label'].astype(str)

            counts = df_merge.groupby(['sub_label', 'main_label']).size().reset_index(name='n')
            counts['percentage'] = counts.groupby('sub_label')['n'].transform(lambda x: (x / x.sum()) * 100)
            n_total = counts['n'].sum()

            group_totals = df_merge.groupby('sub_label').size().reset_index(name='total_n')

            unique_cats = counts['main_label'].unique()
            for category in unique_cats:
                df_cat = counts[counts['main_label'] == category]
                current_color = universal_color_map.get(str(category), '#808080')

                fig.add_trace(go.Bar(
                    x=df_cat['sub_label'], y=df_cat['percentage'], name=str(category),
                    orientation='v', text=df_cat['percentage'].apply(lambda x: f"{x:.1f}%" if x > 5 else ""),
                    textposition='inside', marker_color=current_color
                ))
            
            fig.add_trace(go.Scatter(
                x=group_totals['sub_label'], y=[105] * len(group_totals), 
                text=group_totals['total_n'].apply(lambda x: f"n={x}"),
                mode='text', showlegend=False, textfont=dict(color='black', size=12, family='Arial', weight='bold')
            ))

            fig.update_layout(
                barmode='stack', title=f"<b>{name.upper()}</b> by {name_sub} (Total n={n_total})",
                yaxis=dict(title="Percentage (%)", range=[0, 120], gridcolor='lightgrey'),
                xaxis=dict(title=name_sub, type='category'), showlegend=True,
                legend=dict(orientation="v", yanchor="top", y=1, xanchor="left", x=1.02),
                margin=dict(r=150, t=60), plot_bgcolor='rgba(0,0,0,0)'
            )
            return fig

        else: 
            raw_data = df_to_use[df_to_use['source_id'] == target_id]['source_value'].str.strip()
            
            if mapping:
                def get_clean_label(x):
                    val = mapping.get(str(x))
                    if isinstance(val, dict): return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                raw_data = raw_data[raw_data.astype(str).isin(mapping.keys())]
                clean_data = raw_data.map(get_clean_label)
            else:
                clean_data = raw_data
            
            # Berechnung der Häufigkeit in Prozent für die Darstellung
            counts = clean_data.value_counts(normalize=True) * 100
            n_total = len(clean_data.dropna())
            
            if counts.empty: return go.Figure().update_layout(title=f"No data for {name}")

            for category, value in counts.items():
                current_color = universal_color_map.get(str(category), '#808080')

                fig.add_trace(go.Bar(
                    y=[''], x=[value], name=str(category), orientation='h',
                    text=f"{value:.1f}%" if value > 5 else "", textposition='inside',
                    insidetextanchor='middle', marker_color=current_color
                ))

            fig.update_layout(
                barmode='stack', title=f"<b>{name.upper()}</b> (n={n_total})",
                xaxis=dict(title="Percentage (%)", range=[0, 100]), yaxis=dict(showticklabels=False),
                legend=dict(orientation="h", yanchor="top", y=-0.5, xanchor="center", x=0.5, title_text=""),
                margin=dict(l=20, r=20, t=80, b=180), height=450, plot_bgcolor='rgba(0,0,0,0)' 
            )
            return fig
    
    def get_plotly_histogram(self, target_id, df_input=None):
        """
        Erstellt ein Histogramm für metrische (kontinuierliche) Daten.
        """
        df_to_use = df_input if df_input is not None else self.df
        name, mapping = self.get_metadata(target_id)
        if not name: return go.Figure()
        
        # Datenbereinigung und Typumwandlung
        raw_series = df_to_use[df_to_use['source_id'] == target_id]['source_value']
        raw_series = raw_series.astype(str).str.replace(',', '.')
        data_numeric = pd.to_numeric(raw_series, errors='coerce').dropna()
        
        if data_numeric.empty:
            return go.Figure().update_layout(
                title=f"No data for {name}",
                annotations=[dict(text="No Data", showarrow=False, font_size=20)]
        )

        # Mathematische Logik EXAKT mit der Tabellengenerierung synchronisieren
        counts_orig, bins_orig = np.histogram(data_numeric, bins='auto')
        bin_size = bins_orig[1] - bins_orig[0]

        if bin_size > 1:
            # Regel für große Werte (wie Alter): Ganzzahlen erzwingen
            bin_size = round(bin_size)
            plot_start = np.floor(data_numeric.min())
            plot_end = np.ceil(data_numeric.max()) + bin_size 
        else:
            # Regel für Laborwerte: exakte Schnitte aus der Tabelle verwenden
            plot_start = bins_orig[0]
            plot_end = bins_orig[-1]
            
            # SAUBERE LÖSUNG: Wir addieren ein "Epsilon" (0.000000001) zur Box-Breite, 
            # um mathematische Dezimalfehler auszugleichen. Vergrößert den Plot 
            # mikroskopisch, ohne Patientendaten zu verfälschen!
            bin_size = bin_size + 1e-9

        fig = px.histogram(
            data_numeric,   
            x=data_numeric, 
            title=f"<b>Distribution: {name.upper()}</b> (n={len(data_numeric)})",
            labels={'x': 'Value (Numerical)'},
            color_discrete_sequence=['#74add1'],
            opacity=0.8
        )
        
        fig.update_traces(
            xbins=dict(
                start=plot_start,
                end=plot_end,
                size=bin_size  
            ),
            autobinx=False,
            hovertemplate="<b>Interval:</b> %{x}<br><b>Count:</b> %{y}<extra></extra>"
        )
        fig.update_layout(
            bargap=0.05,
            plot_bgcolor='rgba(0,0,0,0)',
            xaxis=dict(gridcolor='lightgrey', title= name),
            yaxis=dict(gridcolor='lightgrey', title='Absolute Frequency'),
            title_x=0.5 
        )
        
        return fig
 
    def get_plotly_boxplot(self, target_id, df_input=None):
        """
        Erstellt einen Boxplot zur Visualisierung von Streuung und Ausreißern.
        """
        df_to_use = df_input if df_input is not None else self.df
        name, mapping = self.get_metadata(target_id)
        raw_series = df_to_use[df_to_use['source_id'] == target_id]['source_value']
        raw_series = raw_series.astype(str).str.replace(',', '.')
        data_numeric = pd.to_numeric(raw_series, errors='coerce').dropna()
        
        if data_numeric.empty:
            return go.Figure().update_layout(
                title=f"No data for {name}",
                annotations=[dict(text="No Data", showarrow=False, font_size=20)])

        fig = px.box(
            data_numeric, 
            y='source_value', # Vertikal für bessere Lesbarkeit von Ausreißern
            points="all",     # Zeigt individuelle Punkte neben der Box
            title=f"<b>Dispersion & Outliers: {name}</b> (n={len(data_numeric)})",
            labels={'source_value': 'Value'},
            color_discrete_sequence=['#abd9e9']
        )
        fig.update_layout(
            plot_bgcolor='rgba(0,0,0,0)',
            yaxis=dict(gridcolor='lightgrey', title=name),
            xaxis=dict(title=name),
            title_font=dict(size=16)
        )
        
        return fig
    
    def get_figure_by_name(self, user_choice, chart_type='auto', df_input=None, split_by=None):
        """
        Router-Funktion: Leitet die Anfrage basierend auf dem gewählten Typ 
        an die entsprechende Plotly-Generierungsfunktion weiter.
        """
        if isinstance(user_choice, str) and user_choice.startswith('X_'):
            target_id = user_choice
        else:
            target_id = self.get_id_by_name(user_choice)
        
        if not target_id:
            return go.Figure().update_layout(title=f"Variable '{user_choice}' not found.")

        # --- LOGIK FÜR SPLIT_BY (Aufteilung) ---
        # Wenn chart_type 'auto' ist, entscheiden wir nach dem Variablentyp
        if chart_type == 'auto':
            if self.is_numeric_variable(target_id):
                return self.get_plotly_histogram(target_id, df_input=df_input)
            else:
                return self.get_plotly_bar(target_id, df_input=df_input, split_by=split_by)

        # Manuelle Auswahl durch den Nutzer
        elif chart_type == 'bar':
            return self.get_plotly_bar(target_id, df_input=df_input, split_by=split_by)
            
        elif chart_type == 'pie':
            return self.get_plotly_pie(target_id, df_input=df_input, split_by=split_by)
            
        elif chart_type == 'stacked':
            return self.get_plotly_stacked_bar(target_id, df_input=df_input, split_by=split_by)
            
        elif chart_type == 'box':
            return self.get_plotly_boxplot(target_id, df_input=df_input)
            
        elif chart_type == 'hist':
            return self.get_plotly_histogram(target_id, df_input=df_input)

        return self.get_plotly_bar(target_id, df_input=df_input, split_by=split_by)
    
    def get_summary_table(self, target_id, chart_type='auto', df_input=None):
        """
        Generiert die statistische Zusammenfassungstabelle (passend zur Grafik) 
        für das Dash-Frontend.
        """
        df_to_use = df_input if df_input is not None else self.df
        name, mapping = self.get_metadata(target_id)
        if not name: return pd.DataFrame()

        raw_series = df_to_use[df_to_use['source_id'] == target_id]['source_value'].str.strip()

        # --- FALL A: NUMERISCHE VARIABLE (Histogramme/Boxplots) ---
        if self.is_numeric_variable(target_id):
            series = pd.to_numeric(raw_series, errors='coerce').dropna()
            if series.empty: return pd.DataFrame({'Info': ['No Data']})

            # WENN BOXPLOT: Anzeige von Median, Quantilen, Min, Max
            if chart_type == 'box':
                summary_data = {
                    'Statistic (Boxplot)': ['Count (n)', 'Minimum', '1st Quantile (0.25)', 'Median', '3rd Quantile (0.75)', 'Maximum', 'Average (Mean)'],
                    'Value': [len(series), series.min(), series.quantile(0.25), series.median(), series.quantile(0.75), series.max(), round(series.mean(), 2)]
                }
                return pd.DataFrame(summary_data)

            # WENN HISTOGRAMM: Zeige Klassengrenzen (Bins) an
            else:
                general_info = pd.DataFrame({
                    'Interval / Metric': ['TOTAL PATIENTS (n)', 'AVERAGE (Mean)'],
                    'Value': [len(series), round(series.mean(), 2)]
                })
                
                counts_orig, bins_orig = np.histogram(series, bins='auto')
                bin_size = bins_orig[1] - bins_orig[0]

                # Ganzzahlige Breite erzwingen, wenn größer als 1 (z. B. beim Alter)
                if bin_size > 1:
                    bin_size = round(bin_size)
                    start_val = np.floor(series.min())
                    end_val = np.ceil(series.max())
                    bins = np.arange(start_val, end_val + bin_size + 1, bin_size)
                else:
                    # Bei kleinen Werten (z. B. Labor) behalten wir Dezimalstellen
                    bins = bins_orig

                counts, _ = np.histogram(series, bins=bins)
                
                bin_labels = []
                for i in range(len(bins)-1):
                    if bin_size > 1:
                        # Anzeigen von "1950 to 1959", um klarzustellen, dass 1960 nicht enthalten ist
                        start = int(bins[i])
                        end = int(bins[i+1]) - 1 
                        
                        if start == end: 
                            label = f"Year: {start}"
                        else:
                            label = f"{start} to {end}"
                    else:
                        # Für Laborwerte mit Dezimalstellen das ursprüngliche Format beibehalten
                        label = f"{round(bins[i], 2)} to {round(bins[i+1], 2)}"
                    
                    bin_labels.append(label)
                
                intervals_df = pd.DataFrame({
                    'Interval / Metric': bin_labels,
                    'Value': [f"{c} pts ({(c/len(series))*100:.1f}%)" for c in counts]
                })
                return pd.concat([general_info, intervals_df], ignore_index=True)       
        
        # --- FALL B: KATEGORIALE VARIABLE (Pie/Stacked Bar) ---
        else:
            if mapping:
                def get_clean_label(x):
                    val = mapping.get(str(x))
                    if isinstance(val, dict):
                        return val.get('term') or val.get('display') or val.get('name') or str(val)
                    return val
                # Mapping anwenden. Wenn der Code nicht im JSON ist, wird er zu NaN und durch dropna() entfernt
                clean_data = raw_series.astype(str).map(mapping).dropna()
            else:
                clean_data = raw_series

            counts = clean_data.value_counts()
            n_total = counts.sum()
            
            if counts.empty:
                return pd.DataFrame({'Info': ['No valid data found in dictionary']})

            raw_percentages = (clean_data.value_counts(normalize=True) * 100)

            # Ursprüngliche Rundungsregeln (Medical Reporting Standards)
            def format_percentage(val, n):
                if n < 80:
                    return f"({val:.0f}%)*" 
                elif 80 <= n < 150:
                    return f"{val:.0f}%"
                elif 150 <= n < 2000:
                    return f"{val:.1f}%"
                else:
                    return f"{val:.2f}%"

            summary_df = pd.DataFrame({
                # .astype(str) erzwingen, damit Dash DataTable keine Fehler wirft
                'Category': counts.index.astype(str), 
                'Count (n)': counts.values,
                'Percentage (%)': [format_percentage(p, n_total) for p in raw_percentages.values]
            })
            return summary_df
    
    def get_contingency_table(self, main_id, filter_id, df_input=None):
        """
        Erstellt eine Kreuztabelle für zwei kategoriale Variablen 
        (z.B. für Vergleiche zwischen Subgruppen).
        """
        df_to_use = df_input if df_input is not None else self.df
        main_name, main_map = self.get_metadata(main_id)
        filter_name, filter_map = self.get_metadata(filter_id)

        if not main_name or not filter_name:
            return pd.DataFrame()
        
        df_main = df_to_use[df_to_use['source_id'] == main_id][['PID', 'source_value']].copy()
        df_filter = df_to_use[df_to_use['source_id'] == filter_id][['PID', 'source_value']].copy()
        
        merged_df = pd.merge(df_main, df_filter, on='PID', suffixes=('_main', '_filter'))
        
        if merged_df.empty:
            return pd.DataFrame(columns=["No coincident data"])

        # --- SNOMED-LOGIK FÜR DIE KREUZTABELLE ---
        # Hauptvariable mappen
        if main_map:
            def get_clean_label_main(x):
                val = main_map.get(str(x))
                if isinstance(val, dict):
                    return val.get('term') or val.get('display') or val.get('name') or str(val)
                return val
            merged_df = merged_df[merged_df['source_value_main'].astype(str).isin(main_map.keys())]
            merged_df[main_name] = merged_df['source_value_main'].astype(str).str.strip().map(get_clean_label_main)
        else:
            merged_df[main_name] = merged_df['source_value_main']
            
        # Filtervariable (Subgruppe) mappen
        if filter_map:
            def get_clean_label_filter(x):
                val = filter_map.get(str(x))
                if isinstance(val, dict):
                    return val.get('term') or val.get('display') or val.get('name') or str(val)
                return val
            merged_df = merged_df[merged_df['source_value_filter'].astype(str).isin(filter_map.keys())]
            merged_df[filter_name] = merged_df['source_value_filter'].astype(str).str.strip().map(get_clean_label_filter)
        else:
            merged_df[filter_name] = merged_df['source_value_filter']

        # Strings sicherstellen, um Type-Errors in pd.crosstab zu vermeiden
        merged_df[filter_name] = merged_df[filter_name].astype(str)
        merged_df[main_name] = merged_df[main_name].astype(str)

        # Kreuztabelle berechnen
        crosstab = pd.crosstab(merged_df[main_name], merged_df[filter_name], margins=True, margins_name='Total')

        crosstab = crosstab.reset_index()
        crosstab.rename(columns={main_name: 'Category'}, inplace=True)

        return crosstab
    
    def get_correlation_plot(self, id_x, id_y, df_input=None):
        """
        Generiert ein interaktives Streudiagramm (Scatter) mit einer Toleranzellipse 
        nach Pearson für zwei numerische Variablen.
        """
        df_to_use = df_input if df_input is not None else self.df
        name_x, _ = self.get_metadata(id_x)
        name_y, _ = self.get_metadata(id_y)
        
        if not name_x or not name_y: return go.Figure()

        # 1. Extraktion und Bereinigung der Daten (Umwandlung in numerische Werte)
        df_x = df_to_use[df_to_use['source_id'] == id_x][['PID', 'source_value']].copy()
        df_y = df_to_use[df_to_use['source_id'] == id_y][['PID', 'source_value']].copy()
        
        df_x['source_value'] = pd.to_numeric(df_x['source_value'].astype(str).str.replace(',', '.'), errors='coerce')
        df_y['source_value'] = pd.to_numeric(df_y['source_value'].astype(str).str.replace(',', '.'), errors='coerce')
        
        df_x = df_x.dropna()
        df_y = df_y.dropna()

        # Wir verwenden den Median pro Patient, falls mehrere Messungen (Episoden) vorliegen
        df_x = df_x.groupby('PID')['source_value'].median().reset_index()
        df_y = df_y.groupby('PID')['source_value'].median().reset_index()

        # Verknüpfen der Daten über die PID
        df_merged = pd.merge(df_x, df_y, on='PID', suffixes=('_X', '_Y'))
        
        if len(df_merged) < 3:
            return go.Figure().update_layout(title="Not enough data points for correlation (min. 3 required)")

        X = df_merged[['source_value_X', 'source_value_Y']].values
        n_total = len(X)

        # 2. Mathematische Berechnungen für die Ellipse (Pearson)
        mean_vals = np.mean(X, axis=0)
        cov_matrix = np.cov(X, rowvar=False)
        
        # Eigenwerte und Eigenvektoren für die Ausrichtung der Ellipse
        eigenvalues, eigenvectors = np.linalg.eigh(cov_matrix)
        order = eigenvalues.argsort()[::-1]
        eigenvalues, eigenvectors = eigenvalues[order], eigenvectors[:, order]
        
        # Winkel (Theta)
        theta = np.arctan2(eigenvectors[1, 0], eigenvectors[0, 0])
        
        # 2.447 ist die Wurzel von Chi-Quadrat für ein ~95%-Intervall mit 2 Freiheitsgraden
        chi2_val = 2.447 
        width = chi2_val * np.sqrt(eigenvalues[0])
        height = chi2_val * np.sqrt(eigenvalues[1])

        # Parametrisierung zum Zeichnen der Ellipse in Plotly
        t = np.linspace(0, 2 * np.pi, 100)
        x_ellipse = mean_vals[0] + width * np.cos(t) * np.cos(theta) - height * np.sin(t) * np.sin(theta)
        y_ellipse = mean_vals[1] + width * np.cos(t) * np.sin(theta) + height * np.sin(t) * np.cos(theta)

        # 3. Erstellung des Diagramms in Plotly
        fig = go.Figure()
        
        # Streupunkte (Patienten) hinzufügen
        fig.add_trace(go.Scatter(
            x=X[:, 0], y=X[:, 1], mode='markers',
            marker=dict(color='#1f77b4', size=8, opacity=0.6),
            name='Patients', text=df_merged['PID'], hovertemplate="<b>PID:</b> %{text}<br><b>X:</b> %{x}<br><b>Y:</b> %{y}<extra></extra>"
        ))
        
        # Ellipse hinzufügen
        fig.add_trace(go.Scatter(
            x=x_ellipse, y=y_ellipse, mode='lines',
            line=dict(color='black', width=2, dash='dash'),
            name='95% Tolerance Ellipse (Pearson)'
        ))
        
        # Zentroid (Durchschnitt) hinzufügen
        fig.add_trace(go.Scatter(
            x=[mean_vals[0]], y=[mean_vals[1]], mode='markers',
            marker=dict(color='red', size=12, symbol='x'),
            name='Centroid (Mean)'
        ))

        fig.update_layout(
            title=f"<b>Correlation:</b> {name_x} vs {name_y} (n={n_total})",
            xaxis_title=name_x, yaxis_title=name_y,
            plot_bgcolor='rgba(0,0,0,0)',
            legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="center", x=0.5),
            margin=dict(l=20, r=20, t=80, b=100)
        )
        
        # Ränder (Borders) zu den Achsen hinzufügen
        fig.update_xaxes(showline=True, linewidth=1, linecolor='lightgrey', gridcolor='lightgrey')
        fig.update_yaxes(showline=True, linewidth=1, linecolor='lightgrey', gridcolor='lightgrey')

        return fig

    def get_correlation_table(self, id_x, id_y, df_input=None):
        """
        Generiert die Zusammenfassungstabelle für den Korrelationsmodus 
        (inklusive Pearson-Korrelationskoeffizient).
        """
        df_to_use = df_input if df_input is not None else self.df
        name_x, _ = self.get_metadata(id_x)
        name_y, _ = self.get_metadata(id_y)
        
        df_x = df_to_use[df_to_use['source_id'] == id_x][['PID', 'source_value']].copy()
        df_y = df_to_use[df_to_use['source_id'] == id_y][['PID', 'source_value']].copy()
        
        df_x['source_value'] = pd.to_numeric(df_x['source_value'].astype(str).str.replace(',', '.'), errors='coerce')
        df_y['source_value'] = pd.to_numeric(df_y['source_value'].astype(str).str.replace(',', '.'), errors='coerce')
        df_x, df_y = df_x.dropna(), df_y.dropna()

        df_x = df_x.groupby('PID')['source_value'].median().reset_index()
        df_y = df_y.groupby('PID')['source_value'].median().reset_index()

        df_merged = pd.merge(df_x, df_y, on='PID')
        
        if len(df_merged) < 3:
            return pd.DataFrame({'Info': ['Not enough data points']})

        # Pearson-Korrelation berechnen
        r_pearson = df_merged['source_value_x'].corr(df_merged['source_value_y'])

        summary_df = pd.DataFrame({
            'Metric': [
                'Total Patients (n)', 
                'Pearson Correlation Coefficient (r)', 
                f'Average {name_x}', 
                f'Average {name_y}'
            ],
            'Value': [
                len(df_merged),
                round(r_pearson, 4),
                round(df_merged['source_value_x'].mean(), 2),
                round(df_merged['source_value_y'].mean(), 2)
            ]
        })
        return summary_df