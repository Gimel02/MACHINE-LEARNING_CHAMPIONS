"""Consultas históricas de jugadores sobre fuentes locales, sin escritura."""
from pathlib import Path
import unicodedata
import re
import pandas as pd

METRICAS = {'goles':'goals', 'asistencias':'assists', 'minutos':'minutes_played_normalizado', 'disparos':'shots_total', 'tarjetas_amarillas':'yellow_cards', 'tarjetas_rojas':'red_cards'}
FUENTES = {'jugadores':'auxiliares/catalogo_maestro_jugadores.parquet', 'alias':'auxiliares/catalogo_alias_jugadores.parquet', 'estadisticas':'limpios/parquet/estadisticas_jugadores.parquet', 'partidos':'limpios/parquet/partidos.parquet'}

def normalizar(texto):
    texto = unicodedata.normalize('NFKD', str(texto).casefold())
    return ' '.join(re.findall(r'[^\W_]+', ''.join(c for c in texto if not unicodedata.combining(c))))

class ConsultasJugadores:
    def __init__(self, raiz_datos=None, tablas=None):
        self.tablas = tablas if tablas is not None else {k:pd.read_parquet(Path(raiz_datos)/v) for k,v in FUENTES.items()}
        j,a,e,p = (self.tablas[k] for k in ('jugadores','alias','estadisticas','partidos'))
        if j.player_id.duplicated().any() or p.id.duplicated().any() or e.duplicated(['match_id','player_id','team_id']).any():
            raise ValueError('Claves duplicadas en fuentes de jugadores.')
        self.catalogo = j.set_index('player_id').display_name.to_dict()
        self.alias = {}
        for fila in a.itertuples(index=False):
            if fila.player_id in self.catalogo and pd.notna(fila.alias_busqueda):
                self.alias.setdefault(normalizar(fila.alias_busqueda),set()).add(int(fila.player_id))
        for pid,nombre in self.catalogo.items():
            if pd.notna(nombre):
                self.alias.setdefault(normalizar(nombre),set()).add(int(pid))
        self.base = e.merge(p[['id','season','status_state','home_team_id','away_team_id']],left_on='match_id',right_on='id',how='left',validate='many_to_one')
        b = self.base
        validas = b.player_id.isin(self.catalogo) & b.id.notna() & (b.team_id.eq(b.home_team_id)|b.team_id.eq(b.away_team_id))
        self.invalidos = int((~validas).sum())
        self.base = b.loc[validas & b.status_state.eq('final') & b.participacion_consolidada_respaldada.eq(True)].copy()
        if self.base.duplicated(['player_id','match_id']).any():
            raise ValueError('Jugador con múltiples equipos en un partido; revisar antes de sumar.')

    def resolver(self,nombre):
        clave = normalizar(nombre)
        ids = set(self.alias.get(clave, set()))
        if not ids and clave:
            for alias,candidatos in self.alias.items():
                if (' '+clave+' ') in (' '+alias+' '): ids.update(candidatos)
        return [{'player_id':i,'nombre':self.catalogo[i]} for i in sorted(ids)]

    def consultar(self,nombre,temporada):
        if type(temporada) is not int: raise ValueError('Temporada debe ser año inicial entero.')
        candidatos = self.resolver(nombre)
        if len(candidatos)!=1:
            return {'estado':'aclarar' if candidatos else 'no_encontrado','candidatos':candidatos}
        return self._consultar_identidad(candidatos[0], temporada)

    def _consultar_identidad(self, identidad, temporada):
        if type(temporada) is not int: raise ValueError('Temporada inválida.')
        b = self.base.loc[self.base.player_id.eq(identidad['player_id']) & self.base.season.eq(temporada)]
        if b.empty: return {'estado':'sin_datos',**identidad,'temporada':temporada}
        metricas = {}
        for nombre,col in METRICAS.items():
            valores = pd.to_numeric(b[col],errors='coerce')
            validos = valores.notna() & valores.ge(0) & valores.lt(float('inf')) & (valores.mod(1)==0)
            n = int(validos.sum())
            metricas[nombre] = {'valor':int(valores[validos].sum()) if n else None,'registros_disponibles':n,'registros_totales':len(b),'cobertura_completa':n==len(b)}
        return {'estado':'exitoso',**identidad,'temporada':temporada,'partidos':len(b),'metricas':metricas,'match_ids':sorted(int(x) for x in b.match_id),'fuentes':list(FUENTES.values()),'asociaciones_invalidas_globales':self.invalidos,'limitaciones':['Solo partidos finales y participaciones respaldadas del dataset. No representa necesariamente toda la competición.','Las métricas incompletas son sumas de registros disponibles; no son totales garantizados.','Corte histórico: 2026-10-31, según la documentación del proyecto.']}

    def consultar_id(self, player_id, temporada):
        if type(player_id) is not int or player_id not in self.catalogo:
            raise ValueError('Identificador desconocido.')
        # Reutilizar el cálculo individual sin resolver nuevamente un alias ambiguo.
        return self._consultar_identidad({'player_id':player_id,'nombre':self.catalogo[player_id]}, temporada)

    def comparar(self, nombres, temporada):
        if not 2 <= len(nombres) <= 10: raise ValueError('Se requieren de 2 a 10 jugadores.')
        resultados = [self.consultar(n, temporada) for n in nombres]
        ids = [r['player_id'] for r in resultados if r['estado']=='exitoso']
        if len(ids)!=len(set(ids)): raise ValueError('Jugadores duplicados.')
        return {'estado':'exitoso' if all(r['estado']=='exitoso' for r in resultados) else 'parcial', 'temporada':temporada,'resultados':resultados}

    def historial(self, nombre):
        candidatos = self.resolver(nombre)
        if len(candidatos)!=1: return {'estado':'aclarar' if candidatos else 'no_encontrado','candidatos':candidatos}
        pid = candidatos[0]['player_id']
        temporadas = sorted(int(s) for s in self.base.loc[self.base.player_id.eq(pid),'season'].unique())
        return {'estado':'exitoso' if temporadas else 'sin_datos',**candidatos[0],'resultados':[self.consultar_id(pid,s) for s in temporadas]}

    def ranking(self, temporada, metrica='goles', limite=10):
        if type(temporada) is not int or type(limite) is not int or not 1<=limite<=50 or metrica not in (*METRICAS,'partidos'):
            raise ValueError('Parámetros de ranking inválidos.')
        base = self.base.loc[self.base.season.eq(temporada)]
        filas=[]; excluidos=0
        for pid, grupo in base.groupby('player_id'):
            if metrica=='partidos': valor=len(grupo)
            else:
                v=pd.to_numeric(grupo[METRICAS[metrica]],errors='coerce')
                validos=v.notna() & v.ge(0) & v.lt(float('inf')) & v.mod(1).eq(0)
                if not validos.all(): excluidos+=1; continue
                valor=int(v.sum())
            filas.append({'player_id':int(pid),'nombre':self.catalogo[pid],'valor':valor,'partidos':len(grupo)})
        filas.sort(key=lambda r:(-r['valor'],r['player_id']))
        # Incluir todos los empatados en el límite solicitado.
        corte=filas[min(limite,len(filas))-1]['valor'] if filas else None
        seleccion=[r for r in filas if r['valor']>=corte] if filas else []
        anterior=None; puesto=0
        for i,r in enumerate(seleccion,1):
            if r['valor']!=anterior: puesto=i; anterior=r['valor']
            r['puesto']=puesto
        return {'estado':'exitoso' if seleccion else 'sin_datos','temporada':temporada,'metrica':metrica,'limite':limite,'elegibles':len(filas),'excluidos_cobertura':excluidos,'resultados':seleccion,'limitaciones':['Ranking de registros disponibles, no clasificación oficial; solo jugadores con cobertura completa de la métrica. Incluye empates en el corte.']}

    def goles_por_90(self,nombre,temporada):
        r=self.consultar(nombre,temporada)
        if r['estado']!='exitoso': return r
        g,m=r['metricas']['goles'],r['metricas']['minutos']
        r['goles_por_90']=round(90*g['valor']/m['valor'],6) if g['cobertura_completa'] and m['cobertura_completa'] and m['valor']>0 else None
        return r
